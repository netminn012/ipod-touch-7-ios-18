/*
 * kctool - graft prelinked kexts between arm64 kernelcaches (N112 / iPod touch 7)
 *
 * Derived from tools/iphonese-ios16/patchsrc/kextport.c (iPhone SE 1 -> iPad 5,
 * 3 kexts, gap placement, receiver length unchanged). kctool generalizes it:
 *
 *  - N targets from a list file (one bundle ID per line), incl. codeless kexts
 *    (dict-only injection, e.g. AppleTopCaseActuatorHIDDriver).
 *  - Placement follows the layout measured in the real kc_tool outputs
 *    (docs/kc-tool-investigation.md, W1 report): a new segment pair
 *    `extra 0` + `scratch` is appended at the old __PRELINK_INFO position,
 *    __PRELINK_INFO is moved back and extended. Gap placement (kextport's
 *    find_gaps) cannot hold 13 kexts: the largest free run in
 *    __PLK_TEXT_EXEC is ~12.6 KB, total gaps ~522 KB, need ~710 KB.
 *    The 5 SEP kexts kc_tool moved into `extra 0` are NOT moved here
 *    (reason unknown, unnecessary for function).
 *  - Cross-kext references resolve against ALL OSBundleLibraries deps
 *    (generalized match_code / metaclass / vtable machinery), not just the
 *    3 hardcoded private deps. Ground truth (kc17 -> prebuilt18) shows
 *    cross-kext pointers land at different offsets in the receiver, so
 *    same-offset mapping would be wrong.
 *  - ADRP consumers: ADD64/ADD32, LDR/STR any size incl. SIMD, delayed
 *    consumers (look-ahead), data words that merely look like ADRP.
 *  - The `scratch` 5th segment of donor kexts is copied and its KASLR
 *    slots are fixed up like __DATA/__DATA_CONST. The kernel-level
 *    `scratch` segment is emitted zero-filled: kc_tool's 40-byte stub
 *    carries per-build immediates we cannot reproduce (open risk, see docs).
 *  - Output is re-parsed and verified in memory before writing: target set,
 *    untouched kexts byte-identical, changed ranges reported.
 *  - The receiver grows: extra0 + 0x4000 (scratch) + __PRELINK_INFO expansion.
 *    Output is a thin Mach-O; re-pack to FAT/im4p is a separate step.
 *
 * Build: cc -O2 -Wall -Wextra -Werror kctool.c -o kctool
 * Usage: ./kctool <dst_kernel> <src_kernel> <output> <targets-file>
 *   dst/src may be FAT (exactly one plain arm64 slice) or thin.
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <stdbool.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>

/* Mach-O constants */
#define MH_MAGIC_64      0xfeedfacf
#define LC_SEGMENT_64    0x19
#define LC_SYMTAB        0x02

#pragma pack(push, 1)
struct mach_header_64 {
    uint32_t magic, cputype, cpusubtype, filetype;
    uint32_t ncmds, sizeofcmds, flags, reserved;
};

struct load_command {
    uint32_t cmd, cmdsize;
};

struct segment_command_64 {
    uint32_t cmd, cmdsize;
    char segname[16];
    uint64_t vmaddr, vmsize, fileoff, filesize;
    uint32_t maxprot, initprot, nsects, flags;
};

struct section_64 {
    char sectname[16], segname[16];
    uint64_t addr, size;
    uint32_t offset, align, reloff, nreloc, flags;
    uint32_t reserved1, reserved2, reserved3;
};

struct symtab_command {
    uint32_t cmd, cmdsize;
    uint32_t symoff, nsyms, stroff, strsize;
};
#pragma pack(pop)

/* kmod_info offsets (arm64, packed struct) */
#define KMOD_NAME_OFF    0x10
#define KMOD_VERS_OFF    0x50
#define KMOD_ID_OFF      0x08
#define KMOD_REFCOUNT_OFF 0x90
#define KMOD_REFLIST_OFF 0x94
#define KMOD_ADDR_OFF    0x9c
#define KMOD_SIZE_OFF    0xa4
#define KMOD_HDRSIZE_OFF 0xac
#define KMOD_START_OFF   0xb4
#define KMOD_STOP_OFF    0xbc

#define MAX_SEGS  32
#define MAX_SECTS 32
#define MAX_GAPS  512
#define MAX_KEXTS 256

struct seg_info {
    char name[17];
    uint64_t vmaddr, vmsize, fileoff, filesize;
    uint32_t nsects;
    struct {
        char name[17];
        uint64_t addr, size;
        uint32_t offset;
    } sects[MAX_SECTS];
};

struct kext_seg {
    struct seg_info seg;
};

struct kext_info {
    char bundle_id[256];
    uint64_t load_addr;
    uint64_t size;
    uint64_t source_addr;
    uint64_t kmod_info_addr;
    int nseg;
    struct seg_info segs[8];
};

struct gap {
    uint64_t vmaddr;
    uint64_t fileoff;
    uint64_t size;
};

struct kernel {
    uint8_t *data;
    size_t len;
    int nseg;
    struct seg_info segs[MAX_SEGS];
    uint32_t symoff, nsyms, stroff, strsize;
};

/* ---- helpers ---- */

static int seg_by_name(struct kernel *k, const char *name) {
    for (int i = 0; i < k->nseg; i++)
        if (strcmp(k->segs[i].name, name) == 0) return i;
    return -1;
}

static int64_t vm_to_fileoff(struct kernel *k, uint64_t vm) {
    for (int i = 0; i < k->nseg; i++) {
        struct seg_info *s = &k->segs[i];
        if (vm >= s->vmaddr && vm < s->vmaddr + s->filesize)
            return (int64_t)(vm - s->vmaddr + s->fileoff);
    }
    return -1;
}
/* Inverse of vm_to_fileoff (file offset -> VA), for locating KASLR slots. */
static int64_t fileoff_to_va(struct kernel *k, uint64_t fo) {
    for (int i = 0; i < k->nseg; i++) {
        struct seg_info *s = &k->segs[i];
        if (fo >= s->fileoff && fo < s->fileoff + s->filesize)
            return (int64_t)(fo - s->fileoff + s->vmaddr);
    }
    return -1;
}

static void parse_kernel(struct kernel *k) {
    struct mach_header_64 *mh = (struct mach_header_64 *)k->data;
    if (k->len < 32 || mh->magic != MH_MAGIC_64 || mh->cputype != 0x0100000c || (mh->cpusubtype & 0xffffff) != 0 ||
        mh->sizeofcmds > k->len - 32) {
        fprintf(stderr, "Not a Mach-O 64 file\n");
        exit(1);
    }
    uint32_t off = 32;
    k->nseg = 0;
    for (uint32_t i = 0; i < mh->ncmds; i++) {
        if (off > k->len || k->len - off < 8) { fprintf(stderr,"Truncated load command\n"); exit(1); }
        struct load_command *lc = (struct load_command *)(k->data + off);
        if (lc->cmdsize < 8 || lc->cmdsize > k->len - off || off + lc->cmdsize > 32ULL + mh->sizeofcmds) { fprintf(stderr,"Invalid load command size\n"); exit(1); }
        if (lc->cmd == LC_SEGMENT_64) {
            struct segment_command_64 *sc = (struct segment_command_64 *)(k->data + off);
            if (k->nseg == MAX_SEGS || sc->cmdsize < sizeof(*sc) || sc->nsects > MAX_SECTS ||
                sc->nsects * sizeof(struct section_64) > sc->cmdsize - sizeof(*sc) ||
                sc->fileoff > k->len || sc->filesize > k->len - sc->fileoff) {
                fprintf(stderr,"Invalid outer segment\n"); exit(1);
            }
            struct seg_info *si = &k->segs[k->nseg++];
            memset(si, 0, sizeof(*si));
            memcpy(si->name, sc->segname, 16); si->name[16] = 0;
            si->vmaddr = sc->vmaddr;
            si->vmsize = sc->vmsize;
            si->fileoff = sc->fileoff;
            si->filesize = sc->filesize;
            si->nsects = sc->nsects;
            struct section_64 *sec = (struct section_64 *)(k->data + off + sizeof(struct segment_command_64));
            for (uint32_t j = 0; j < sc->nsects && j < MAX_SECTS; j++) {
                memcpy(si->sects[j].name, sec[j].sectname, 16);
                si->sects[j].name[16] = 0;
                si->sects[j].addr = sec[j].addr;
                si->sects[j].size = sec[j].size;
                si->sects[j].offset = sec[j].offset;
            }
        } else if (lc->cmd == LC_SYMTAB) {
            if (lc->cmdsize < sizeof(struct symtab_command)) exit(1);
            struct symtab_command *st = (struct symtab_command *)(k->data + off);
            k->symoff = st->symoff;
            k->nsyms = st->nsyms;
            k->stroff = st->stroff;
            k->strsize = st->strsize;
        }
        off += lc->cmdsize;
    }
    if (!k->nsyms || k->symoff > k->len || k->nsyms > (k->len-k->symoff)/16 ||
        k->stroff > k->len || k->strsize > k->len-k->stroff) {
        fprintf(stderr,"Missing or invalid symbol table\n"); exit(1);
    }
    for (uint32_t i=0;i<k->nsyms;i++) {
        uint32_t name; memcpy(&name,k->data+k->symoff+i*16,4);
        if(name>=k->strsize || !memchr(k->data+k->stroff+name,0,k->strsize-name)) {
            fprintf(stderr,"Invalid symbol name\n");exit(1);
        }
    }
}

static void parse_kext_segs(struct kernel *k, uint64_t load_addr, struct kext_info *ki) {
    int64_t fo = vm_to_fileoff(k, load_addr);
    if (fo < 0 || k->len-(uint64_t)fo<32) return;
    struct mach_header_64 *mh = (struct mach_header_64 *)(k->data + fo);
    if (mh->magic != MH_MAGIC_64 || mh->sizeofcmds>k->len-(uint64_t)fo-32) return;
    uint32_t off = (uint32_t)fo + 32;
    ki->nseg = 0;
    for (uint32_t i = 0; i < mh->ncmds; i++) {
        if (off > k->len || k->len - off < 8) { fprintf(stderr,"Truncated load command\n"); exit(1); }
        struct load_command *lc = (struct load_command *)(k->data + off);
        if (lc->cmdsize < 8 || lc->cmdsize > k->len - off || off+lc->cmdsize>(uint64_t)fo+32+mh->sizeofcmds) { fprintf(stderr,"Invalid load command size\n"); exit(1); }
        if (lc->cmd == LC_SEGMENT_64) {
            struct segment_command_64 *sc = (struct segment_command_64 *)(k->data + off);
            if (ki->nseg == 8 || sc->cmdsize < sizeof(*sc) || sc->nsects > MAX_SECTS ||
                sc->nsects * sizeof(struct section_64) > sc->cmdsize - sizeof(*sc)) {
                fprintf(stderr,"Invalid kext segment\n"); exit(1);
            }
            struct seg_info *si = &ki->segs[ki->nseg++];
            memset(si, 0, sizeof(*si));
            memcpy(si->name, sc->segname, 16); si->name[16] = 0;
            si->vmaddr = sc->vmaddr;
            si->vmsize = sc->vmsize;
            si->fileoff = sc->fileoff;
            si->filesize = sc->filesize;
            si->nsects = sc->nsects;
            int64_t backing=vm_to_fileoff(k,si->vmaddr);
            if(si->vmsize<si->filesize || (si->filesize &&
                (backing<0 || si->filesize>k->len-(uint64_t)backing))) {
                fprintf(stderr,"Kext segment has no backing\n");exit(1);
            }
            struct section_64 *sec = (struct section_64 *)(k->data + off + sizeof(struct segment_command_64));
            for (uint32_t j = 0; j < sc->nsects && j < MAX_SECTS; j++) {
                memcpy(si->sects[j].name, sec[j].sectname, 16);
                si->sects[j].name[16] = 0;
                si->sects[j].addr = sec[j].addr;
                si->sects[j].size = sec[j].size;
                si->sects[j].offset = sec[j].offset;
            }
        }
        off += lc->cmdsize;
    }
}

/* ---- XML plist helpers ---- */

static char *find_prelink_info(struct kernel *k, uint64_t *offset, uint64_t *max_size) {
    int si = seg_by_name(k, "__PRELINK_INFO");
    if (si < 0) return NULL;
    struct seg_info *s = &k->segs[si];
    if (!memchr(k->data + s->fileoff,0,s->filesize)) {
        fprintf(stderr,"Unterminated prelink plist\n"); exit(1);
    }
    *offset = s->fileoff;
    *max_size = s->filesize;
    return (char *)(k->data + s->fileoff);
}

static char *extract_kext_dict(const char *, const char *);
static char *expand_xml(const char *, const char *, int);

/* Find a kext entry in the plist by bundle ID, return its load addr + kmod addr */
static bool find_kext_in_plist(const char *plist, const char *bundle_id,
                               uint64_t *load_addr, uint64_t *size,
                               uint64_t *source_addr, uint64_t *kmod_info)
{
    char *raw = extract_kext_dict(plist,bundle_id);
    if (!raw) return false;
    char *entry = expand_xml(raw,plist,0); free(raw);
    const char *keys[] = {"_PrelinkExecutableLoadAddr", "_PrelinkExecutableSize",
                          "_PrelinkExecutableSourceAddr", "_PrelinkKmodInfo"};
    uint64_t *values[] = {load_addr,size,source_addr,kmod_info};
    for (int i=0;i<4;i++) {
        char needle[128]; snprintf(needle,sizeof(needle),"<key>%s</key>",keys[i]);
        const char *q=strstr(entry,needle);
        if (!q || !(q=strstr(q,"<integer")) || !(q=strchr(q,'>'))) { free(entry); return false; }
        *values[i]=strtoull(q+1,NULL,0);
    }
    free(entry); return true;
}

/* Donor dicts produced by kc_tool lack _PrelinkExecutableSourceAddr (both
 * kc17 and prebuilt18 injected entries omit it); treat it as optional
 * (= LoadAddr) and do not re-add it to injected entries. */
static bool find_kext_in_donor_plist(const char *plist, const char *bundle_id,
                               uint64_t *load_addr, uint64_t *size,
                               uint64_t *source_addr, uint64_t *kmod_info)
{
    char *raw = extract_kext_dict(plist, bundle_id);
    if (!raw) return false;
    char *entry = expand_xml(raw, plist, 0); free(raw);
    const char *keys[] = {"_PrelinkExecutableLoadAddr", "_PrelinkExecutableSize", "_PrelinkKmodInfo"};
    uint64_t *values[] = {load_addr, size, kmod_info};
    for (int i = 0; i < 3; i++) {
        char needle[128]; snprintf(needle, sizeof(needle), "<key>%s</key>", keys[i]);
        const char *q = strstr(entry, needle);
        if (!q || !(q = strstr(q, "<integer")) || !(q = strchr(q, '>'))) { free(entry); return false; }
        *values[i] = strtoull(q + 1, NULL, 0);
    }
    const char *q = strstr(entry, "<key>_PrelinkExecutableSourceAddr</key>");
    if (q && (q = strstr(q, "<integer")) && (q = strchr(q, '>')))
        *source_addr = strtoull(q + 1, NULL, 0);
    else
        *source_addr = *load_addr;
    free(entry); return true;
}

/* ---- KASLR offset table ---- */

struct kaslr_table {
    uint64_t plist_data_fileoff;  /* file offset of the base64 <data> content start */
    uint64_t base64_len;
    uint32_t *offsets;
    uint32_t count;
    uint64_t prelink_text_base;
};

/* Simple base64 decoder */
static int b64_val(char c) {
    if (c >= 'A' && c <= 'Z') return c - 'A';
    if (c >= 'a' && c <= 'z') return c - 'a' + 26;
    if (c >= '0' && c <= '9') return c - '0' + 52;
    if (c == '+') return 62;
    if (c == '/') return 63;
    return -1;
}

static uint8_t *b64_decode(const char *in, size_t in_len, size_t *out_len) {
    uint8_t *out = malloc(in_len);
    size_t oi = 0;
    uint32_t buf = 0;
    int bits = 0;
    for (size_t i = 0; i < in_len; i++) {
        int v = b64_val(in[i]);
        if (v < 0) continue;
        buf = (buf << 6) | v;
        bits += 6;
        if (bits >= 8) {
            bits -= 8;
            out[oi++] = (buf >> bits) & 0xff;
        }
    }
    *out_len = oi;
    return out;
}

/* Simple base64 encoder */
static const char b64_chars[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

static char *b64_encode(const uint8_t *in, size_t in_len, size_t *out_len) {
    size_t olen = 4 * ((in_len + 2) / 3);
    char *out = malloc(olen + 1);
    size_t oi = 0;
    for (size_t i = 0; i < in_len; i += 3) {
        uint32_t n = (uint32_t)in[i] << 16;
        if (i + 1 < in_len) n |= (uint32_t)in[i+1] << 8;
        if (i + 2 < in_len) n |= (uint32_t)in[i+2];
        out[oi++] = b64_chars[(n >> 18) & 0x3f];
        out[oi++] = b64_chars[(n >> 12) & 0x3f];
        out[oi++] = (i + 1 < in_len) ? b64_chars[(n >> 6) & 0x3f] : '=';
        out[oi++] = (i + 2 < in_len) ? b64_chars[n & 0x3f] : '=';
    }
    out[oi] = 0;
    *out_len = oi;
    return out;
}

static bool parse_kaslr_table(struct kernel *k, struct kaslr_table *kt) {
    uint64_t pi_off, pi_max;
    char *plist = find_prelink_info(k, &pi_off, &pi_max);
    if (!plist) return false;

    int si = seg_by_name(k, "__PRELINK_TEXT");
    if (si < 0) return false;
    kt->prelink_text_base = k->segs[si].vmaddr;

    const char *key = strstr(plist, "_PrelinkLinkKASLROffsets");
    if (!key) return false;
    const char *data_start = strstr(key, "<data");
    if (!data_start) return false;
    data_start = strchr(data_start, '>');
    if (!data_start) return false;
    data_start++;
    const char *data_end = strstr(data_start, "</data>");
    if (!data_end) return false;

    kt->plist_data_fileoff = pi_off + (data_start - plist);
    kt->base64_len = data_end - data_start;

    size_t decoded_len;
    uint8_t *decoded = b64_decode(data_start, data_end - data_start, &decoded_len);
    if (decoded_len < 4) { free(decoded); return false; }

    memcpy(&kt->count, decoded, 4);
    if (kt->count > (decoded_len-4)/4) { free(decoded); return false; }

    kt->offsets = malloc(kt->count * 4);
    memcpy(kt->offsets, decoded + 4, kt->count * 4);
    free(decoded);
    return true;
}

/* ---- The main grafting logic ---- */

struct placement {
    uint64_t text_vm, text_fo;       /* __TEXT (Mach-O header) */
    uint64_t texec_vm, texec_fo;     /* __TEXT_EXEC */
    uint64_t data_vm, data_fo;       /* __DATA */
    uint64_t dconst_vm, dconst_fo;   /* __DATA_CONST */
    uint64_t scratch_vm, scratch_fo; /* `scratch` 5th segment, 0 if absent */
    bool has_scratch;
};

static void copy_and_fixup_segment(uint8_t *dst, struct kernel *src_k,
                                   struct seg_info *src_seg,
                                   uint64_t dst_fo, uint64_t dst_vm)
{
    (void)dst_vm;
    if (src_seg->filesize == 0) return;
    int64_t src_fo = vm_to_fileoff(src_k, src_seg->vmaddr);
    if (src_fo < 0) {
        fprintf(stderr, "Kext segment %s has no backing in source kernel; refusing output\n", src_seg->name);
        exit(1);
    }
    memcpy(dst + dst_fo, src_k->data + src_fo, src_seg->filesize);
}

/* Rewrite the kext's inner Mach-O header to reflect new addresses */
static void rewrite_kext_header(uint8_t *out, uint64_t header_fo,
                                struct kext_info *ki, struct placement *pl, bool runtime_offsets)
{
    (void)ki;
    struct mach_header_64 *mh = (struct mach_header_64 *)(out + header_fo);
    if (mh->magic != MH_MAGIC_64) return;

    uint32_t off = (uint32_t)header_fo + 32;
    for (uint32_t i = 0; i < mh->ncmds; i++) {
        struct load_command *lc = (struct load_command *)(out + off);
        if (lc->cmd == LC_SEGMENT_64) {
            struct segment_command_64 *sc = (struct segment_command_64 *)(out + off);
            uint64_t new_vm = 0, new_fo = 0;

            if (strncmp(sc->segname, "__TEXT", 6) == 0 && sc->segname[6] == 0) {
                new_vm = pl->text_vm; new_fo = pl->text_fo;
            } else if (strncmp(sc->segname, "__TEXT_EXEC", 11) == 0) {
                new_vm = pl->texec_vm; new_fo = pl->texec_fo;
            } else if (strncmp(sc->segname, "__DATA_CONST", 12) == 0) {
                new_vm = pl->dconst_vm; new_fo = pl->dconst_fo;
            } else if (strncmp(sc->segname, "__DATA", 6) == 0 && sc->segname[6] == 0) {
                new_vm = pl->data_vm; new_fo = pl->data_fo;
            } else if (strncmp(sc->segname, "scratch", 7) == 0) {
                new_vm = pl->scratch_vm; new_fo = pl->scratch_fo;
            } else if (strncmp(sc->segname, "__LINKEDIT", 10) == 0) {
                if (sc->vmsize || sc->filesize) { fprintf(stderr,"Nonempty kext LINKEDIT unsupported\n"); exit(1); }
                sc->vmaddr = 0; sc->fileoff = 0;
                /* No donor linkedit storage survives in the receiver. */
                off += lc->cmdsize;
                continue;
            }

            if (new_vm) {
                /* Native KCGEN embedded offsets describe the runtime image.
                 * Charger mode also uses storage earlier in the physical file. */
                uint64_t relative=runtime_offsets?new_vm-pl->text_vm:new_fo-header_fo;
                if ((runtime_offsets?new_vm<pl->text_vm:new_fo<header_fo) || relative > UINT32_MAX) {
                    fprintf(stderr,"Kext segment cannot be represented relative to header\n"); exit(1);
                }
                uint64_t old_vm = sc->vmaddr;
                uint64_t old_fo = sc->fileoff;

                /* Update sections */
                struct section_64 *sec = (struct section_64 *)(out + off + sizeof(struct segment_command_64));
                for (uint32_t j = 0; j < sc->nsects; j++) {
                    uint64_t sect_delta = sec[j].addr - old_vm;
                    sec[j].addr = new_vm + sect_delta;
                    if (sec[j].size > 0 && sec[j].offset != 0) {
                        sec[j].offset = (uint32_t)(relative + (sec[j].offset - old_fo));
                    }
                }
                sc->vmaddr = new_vm;
                sc->fileoff = relative;
            }
        }
        off += lc->cmdsize;
    }
}

/* Fix up KASLR-tracked pointers in DATA and DATA_CONST regions */
static uint64_t placed_base(const char *name, const struct placement *p) {
    if (!strcmp(name, "__TEXT")) return p->text_vm;
    if (!strcmp(name, "__TEXT_EXEC")) return p->texec_vm;
    if (!strcmp(name, "__DATA")) return p->data_vm;
    if (!strcmp(name, "__DATA_CONST")) return p->dconst_vm;
    if (!strcmp(name, "scratch")) return p->scratch_vm;
    return 0;
}

/* Cross-build private bindings: compare unique instruction windows in the
 * dependency, masking only PC-relative operands and ADRP consumer offsets.
 * Both source and receiver must contain the window exactly once. Independent
 * windows and data xrefs must agree. No UUIDs or segment-relative guesses. */
struct code_image { uint64_t base; size_t count; uint32_t *raw, *norm; };
struct dependency { char name[256]; struct code_image code[2];struct kext_info image[2]; };
#define MAX_DEPS 64
static struct dependency dependencies[MAX_DEPS];static unsigned dependency_count;
static struct dependency *dependency_for(uint64_t value) {
    for(unsigned i=0;i<dependency_count;i++)for(int j=0;j<dependencies[i].image[0].nseg;j++) {
        struct seg_info *s=&dependencies[i].image[0].segs[j];
        if(value>=s->vmaddr && value-s->vmaddr<s->filesize)return &dependencies[i];
    }
    return NULL;
}
/* Same lookup in the destination kernel's image[1]. Used by the
 * match_vtable corroboration check (2027-01-01 review): a candidate must
 * land in the same dependency as the source value. */
static struct dependency *dependency_for_dst(uint64_t value) {
    for(unsigned i=0;i<dependency_count;i++)for(int j=0;j<dependencies[i].image[1].nseg;j++) {
        struct seg_info *s=&dependencies[i].image[1].segs[j];
        if(value>=s->vmaddr && value-s->vmaddr<s->filesize)return &dependencies[i];
    }
    return NULL;
}
static struct { uint64_t src,dst; } bindings[4096];
static unsigned nbindings;
/* Vtable alignment only runs in phase 2, when the bindings cache is
 * complete (see vt_anchor); set by retry_deferred(). */
static bool g_vtable_enabled = false;
static uint32_t u32(const void *p) { uint32_t v; memcpy(&v,p,4); return v; }
static uint64_t u64(const void *p) { uint64_t v; memcpy(&v,p,8); return v; }
static int64_t sx(uint64_t v,unsigned b) { return (int64_t)(v^(1ULL<<(b-1)))-(int64_t)(1ULL<<(b-1)); }
static bool pagepair(uint32_t a,uint32_t b) {
    /* Consumer opcodes: ADD (0x91000000), LDR x (0xf9400000), STR x
     * (0xf9000000). STR x was omitted before 2026-12-29, which hid all 12
     * __DATA zero-region ADRP xrefs (the "no ADRP xref in donor" claim was
     * wrong: the xrefs exist, the opcode was missing). */
    return (a&0x9f000000)==0x90000000 && ((b>>5)&31)==(a&31) &&
        ((b&0xffc00000)==0x91000000 || (b&0xffc00000)==0xf9400000 ||
         (b&0xffc00000)==0xf9000000);
}
static uint64_t pair_target(struct code_image *c,size_t i) {
    uint32_t a=c->raw[i],b=c->raw[i+1];
    /* LDR x and STR x both scale the 12-bit immediate by 8 (scale 3);
     * ADD is unscaled (0). */
    unsigned scale = ((b&0xffc00000)==0xf9400000 || (b&0xffc00000)==0xf9000000) ? 3 : 0;
    return ((c->base+i*4)&~4095ULL) + sx(((a>>5&0x7ffff)<<2)|(a>>29&3),21)*4096 +
        ((uint64_t)(b>>10&4095) << scale);
}
/* Build normalized __TEXT_EXEC images for every cross-kext dependency, so
 * match_code / metaclass / vtable resolution works for any OSBundleLibraries
 * dep, not just the 3 hardcoded private deps of the original kextport.
 * A dep without a usable __TEXT_EXEC image in either kernel is skipped with
 * a warning; translate() still fails loudly if a reference actually needs it. */
/* ---- Function-level fallback for code pointers ----
 * match_code fails when a dependency function was recompiled with different
 * basic-block order between 17.7 and 18.7: no exact instruction window
 * survives. Fall back to identifying the FUNCTION by its (order-independent)
 * multiset of normalized instructions, then locating the pointer inside it
 * by a short anchor sequence. Every step requires uniqueness; anything
 * ambiguous returns 0 (loud failure upstream), never a guess. */
struct func_entry { uint32_t start, end, len; uint32_t *sorted; };
static struct func_entry *g_funcs[2][64];
static unsigned g_nfuncs[2][64];
static bool g_funcs_built[2][64];
static int cmp_u32(const void *a, const void *b) {
    uint32_t x = *(const uint32_t *)a, y = *(const uint32_t *)b;
    return (x > y) - (x < y);
}
/* Split a code image into ret-delimited functions (ret 0xd65f03c0, trailing
 * nop/zero padding skipped). */
static void build_func_table(unsigned di, int which) {
    if (g_funcs_built[which][di]) return;
    g_funcs_built[which][di] = true;
    struct code_image *c = &dependencies[di].code[which];
    unsigned cap = 64, n = 0;
    struct func_entry *f = malloc(cap * sizeof(*f));
    uint32_t start = 0;
    for (uint32_t i = 0; i < c->count; i++) {
        if (c->raw[i] == 0xd65f03c0) {
            uint32_t j = i + 1;
            while (j < c->count && (c->raw[j] == 0xd503201f || c->raw[j] == 0)) j++;
            if (n == cap) { cap *= 2; f = realloc(f, cap * sizeof(*f)); }
            f[n].start = start; f[n].end = i + 1; f[n].len = f[n].end - f[n].start;
            f[n].sorted = malloc(f[n].len * sizeof(uint32_t));
            memcpy(f[n].sorted, c->norm + start, f[n].len * sizeof(uint32_t));
            qsort(f[n].sorted, f[n].len, sizeof(uint32_t), cmp_u32);
            n++;
            start = j;
            if (j > i + 1) i = j - 1;
        }
    }
    if (start < c->count) {
        if (n == cap) { cap *= 2; f = realloc(f, cap * sizeof(*f)); }
        f[n].start = start; f[n].end = (uint32_t)c->count; f[n].len = f[n].end - f[n].start;
        f[n].sorted = malloc(f[n].len * sizeof(uint32_t));
        memcpy(f[n].sorted, c->norm + start, f[n].len * sizeof(uint32_t));
        qsort(f[n].sorted, f[n].len, sizeof(uint32_t), cmp_u32);
        n++;
    }
    g_funcs[which][di] = f; g_nfuncs[which][di] = n;
}
/* Multiset intersection size of two sorted word arrays. */
static unsigned multiset_overlap(const uint32_t *a, unsigned na, const uint32_t *b, unsigned nb) {
    unsigned i = 0, j = 0, hit = 0;
    while (i < na && j < nb) {
        if (a[i] == b[j]) { hit++; i++; j++; }
        else if (a[i] < b[j]) i++;
        else j++;
    }
    return hit;
}
static uint64_t match_function(struct kernel *src, struct kernel *dst, struct dependency *dep, uint64_t value) {
    (void)src; (void)dst;
    if (!dep) return 0;
    unsigned di = (unsigned)(dep - dependencies);
    if (di >= MAX_DEPS) return 0;
    struct code_image *s = &dep->code[0], *d = &dep->code[1];
    if (value < s->base || value - s->base >= (uint64_t)s->count * 4 || (value - s->base) % 4) return 0;
    size_t idx = (size_t)((value - s->base) / 4);
    build_func_table(di, 0);
    build_func_table(di, 1);
    /* Source function containing idx. */
    struct func_entry *sf = NULL;
    for (unsigned i = 0; i < g_nfuncs[0][di]; i++)
        if (idx >= g_funcs[0][di][i].start && idx < g_funcs[0][di][i].end) { sf = &g_funcs[0][di][i]; break; }
    if (!sf || sf->len < 8) return 0;
    /* Rank dst functions by multiset overlap. Several may tie (duplicate /
     * identical functions); the anchor below is the tiebreaker, so collect
     * every candidate scoring >= 0.5 instead of demanding a margin. */
    struct { struct func_entry *f; double score; } cands[16];
    unsigned ncand = 0;
    double best = 0;
    for (unsigned i = 0; i < g_nfuncs[1][di]; i++) {
        struct func_entry *df = &g_funcs[1][di][i];
        unsigned ov = multiset_overlap(sf->sorted, sf->len, df->sorted, df->len);
        /* Denominator is the SOURCE length: a tiny dst function whose one
         * word happens to be in the src multiset must score ~0, not 1. */
        double score = sf->len ? (double)ov / (double)sf->len : 0;
        if (score < 0.5) continue;
        if (score > best) best = score;
        /* Insert sorted by score (descending), keep top 16. */
        unsigned pos = ncand;
        if (ncand < 16) ncand++;
        else if (score <= cands[15].score) continue;
        else pos = 15;
        while (pos > 0 && cands[pos-1].score < score) { cands[pos] = cands[pos-1]; pos--; }
        cands[pos].f = df; cands[pos].score = score;
    }
    if (getenv("KCTOOL_DEBUG_MF")) fprintf(stderr, "mf: %llx dep=%s srcfunc len=%u best=%.2f ncand=%u\n",
            (unsigned long long)value, dep->name, sf->len, best, ncand);
    if (!ncand) return 0;
    /* Anchor: normalized words starting at the pointer, growing until the
     * sequence occurs exactly once inside a candidate dst function. Exactly
     * one candidate may yield an anchor; more than one is ambiguous. */
    static const unsigned anchor_sizes[] = {4, 6, 8, 12, 16};
    uint64_t found = 0;
    unsigned nfound = 0;
    for (unsigned ci = 0; ci < ncand; ci++) {
        struct func_entry *bf = cands[ci].f;
        for (unsigned ai = 0; ai < 5; ai++) {
            unsigned k = anchor_sizes[ai];
            if (idx + k > sf->end) continue;
            unsigned occ = 0, where = 0;
            for (uint32_t j = bf->start; j + k <= bf->end; j++) {
                if (!memcmp(s->norm + idx, d->norm + j, k * 4)) { occ++; where = j; }
            }
            if (getenv("KCTOOL_DEBUG_MF")) fprintf(stderr, "mf: %llx cand %u score=%.2f anchor k=%u occ=%u\n",
                    (unsigned long long)value, ci, cands[ci].score, k, occ);
            if (occ == 1) {
                uint64_t result = d->base + (uint64_t)where * 4;
                if (nfound && found != result) return 0; /* ambiguous */
                found = result; nfound++;
                break; /* next candidate */
            }
        }
    }
    if (nfound == 1) {
        printf("  Function binding %llx -> %llx (%s, overlap %.2f)\n",
               (unsigned long long)value, (unsigned long long)found, dep->name, best);
        /* NOTE: the two %llx are value -> result; fix below. */
        return found;
    }
    return 0;
}

static void build_dep_images(struct kernel *src, struct kernel *dst,
                             char (*names)[256], unsigned ndep) {
    dependency_count = 0;
    for (unsigned dep = 0; dep < ndep; dep++) {
        if (dependency_count == MAX_DEPS) { fprintf(stderr, "Too many dependencies\n"); exit(1); }
        struct code_image *ac = dependencies[dependency_count].code;
        struct kext_info *ap = dependencies[dependency_count].image;
        struct kernel *ks[] = {src, dst};
        bool ok = true;
        for (int k = 0; k < 2 && ok; k++) {
            uint64_t addr = 0, sz = 0, sa = 0, km = 0, po = 0, ps = 0;
            char *xml = find_prelink_info(ks[k], &po, &ps);
            if (xml) find_kext_in_plist(xml, names[dep], &addr, &sz, &sa, &km);
            if (!addr) { ok = false; break; }
            parse_kext_segs(ks[k], addr, &ap[k]);
            for (int s = 0; s < ap[k].nseg; s++) {
                struct seg_info *seg = &ap[k].segs[s];
                if (strcmp(seg->name, "__TEXT_EXEC")) continue;
                struct code_image *c = &ac[k]; c->base = seg->vmaddr; c->count = seg->filesize / 4;
                int64_t fo = vm_to_fileoff(ks[k], c->base);
                if (fo < 0 || seg->filesize > ks[k]->len - (uint64_t)fo) exit(1);
                c->raw = malloc(c->count * 4); c->norm = malloc(c->count * 4);
                memcpy(c->raw, ks[k]->data + fo, c->count * 4);
                for (size_t j = 0; j < c->count; j++) {
                    uint32_t w = c->raw[j], n = w;
                    if ((w & 0x9f000000) == 0x90000000 || (w & 0x9f000000) == 0x10000000) n &= ~0x60ffffe0U;
                    else if ((w & 0x7c000000) == 0x14000000) n &= 0xfc000000;
                    else if ((w & 0xff000010) == 0x54000000 || (w & 0x7e000000) == 0x34000000 ||
                            (w & 0x3b000000) == 0x18000000) n &= ~0xffffe0U;
                    else if ((w & 0x7e000000) == 0x36000000) n &= ~0x7ffe0U;
                    c->norm[j] = n;
                }
                for (size_t j = 0; j < c->count; j++) if ((c->raw[j] & 0x9f000000) == 0x90000000)
                    for (size_t t = j + 1; t < c->count && t < j + 6; t++) if (pagepair(c->raw[j], c->raw[t])) {
                        c->norm[t] &= ~(4095U << 10); break;
                    }
            }
            if (!ac[k].count) ok = false;
        }
        if (!ok) {
            fprintf(stderr, "  Dep %s: no usable __TEXT_EXEC image in one kernel; skipped (references to it will fail loudly)\n", names[dep]);
            for (int k = 0; k < 2; k++) { free(ac[k].raw); free(ac[k].norm); ac[k].raw = ac[k].norm = NULL; ac[k].count = 0; }
            continue;
        }
        snprintf(dependencies[dependency_count].name, sizeof(dependencies[dependency_count].name), "%s", names[dep]);
        dependency_count++;
    }
    printf("Dependency code images: %u\n", dependency_count);
}
static void agree(uint64_t *result,uint64_t candidate) {
    if(*result && *result!=candidate) { fprintf(stderr,"Conflicting private binding evidence\n");exit(1); }
    *result=candidate;
}
static uint64_t match_code(uint64_t addr) {
    struct dependency *dep=dependency_for(addr);if(!dep)return 0;
    struct code_image *s=&dep->code[0],*d=&dep->code[1];
    if(addr<s->base || addr-s->base>=s->count*4 || (addr-s->base)%4)return 0;
    size_t idx=(addr-s->base)/4;
    /* Largest window wins: a 64-word normalized window matching exactly once
     * in both images is far stronger evidence than a 12-word one, and small
     * windows starting at a generic prologue can match a *different*
     * function (false positive) and must not veto the large-window consensus.
     * Within one size, two distinct candidates are a genuine conflict. */
    /* Small windows (8/6/4) are a last tier: they only run when no larger
     * window matches, and still require uniqueness in both images. */
    unsigned sizes[]={64,48,32,24,16,12,8,6,4};
    for(unsigned nidx=0;nidx<9;nidx++) {
        size_t n=sizes[nidx],before[]={0,n/2,n-1};
        uint64_t cand=0; bool conflict=false;
        for(int q=0;q<3;q++) {
            if(idx<before[q])continue;
            size_t start=idx-before[q]; if(start+n>s->count)continue;
            size_t hits=0,where=0;
            for(size_t j=0;j+n<=s->count;j++)if(!memcmp(s->norm+start,s->norm+j,n*4))hits++;
            if(hits!=1)continue;
            hits=0;
            for(size_t j=0;j+n<=d->count;j++)if(!memcmp(s->norm+start,d->norm+j,n*4)) {hits++;where=j;}
            if(hits==1) {
                uint64_t c=d->base+(where+before[q])*4;
                if(cand && cand!=c) conflict=true;
                cand=c;
            }
        }
        /* Positions disagreeing within one size mean the window is too
         * small to be decisive (e.g. a generic prologue matching another
         * function): skip this size and try smaller ones. The function-level
         * fallback, not a hard failure, is the next step. */
        if(conflict) continue;
        if(cand) return cand;
    }
    return 0;
}
static uint64_t named_symbol(struct kernel *src,struct kernel *dst,uint64_t value) {
    uint64_t result=0;
    for(uint32_t i=0;i<src->nsyms;i++) {
        const uint8_t *s=src->data+src->symoff+i*16;
        if(u64(s+8)!=value)continue;
        const char *name=(char *)src->data+src->stroff+u32(s);
        for(uint32_t j=0;j<dst->nsyms;j++) {
            const uint8_t *d=dst->data+dst->symoff+j*16;
            if(u64(d+8) && !strcmp(name,(char *)dst->data+dst->stroff+u32(d)))agree(&result,u64(d+8));
        }
    }
    return result;
}
/* Check the base-class ABI before accepting a vtable/metaclass record.
 * Exported slots must retain exact symbol identity and all private slots with
 * matching code must retain their indices. Private implementations can change
 * across releases; these remain at the same slot between the named anchors. */
static void check_vtable(struct kernel *src,struct kernel *dst,uint64_t a,uint64_t b) {
    int64_t af=vm_to_fileoff(src,a),bf=vm_to_fileoff(dst,b);
    if(af<0 || bf<0 || src->len-(uint64_t)af<16 || dst->len-(uint64_t)bf<16 ||
       u64(src->data+af) || u64(src->data+af+8) || u64(dst->data+bf) || u64(dst->data+bf+8)){fprintf(stderr,"check_vtable: header check failed src=%llx dst=%llx af=%lld bf=%lld\n",(unsigned long long)a,(unsigned long long)b,(long long)af,(long long)bf);exit(1);}
    /* Collect both tables (they may end at different lengths: methods are
     * added/removed across versions). Then compare as MULTISETS, not slot by
     * slot: a single inserted method shifts every later slot by one, which
     * looks like a total mismatch to a positional check but is genuine
     * evolution (verified: __cxa_pure_virtual at src +0x5e8 appears at dst
     * +0x5f8, i.e. a one-slot shift). A wrong mapping has a nearly disjoint
     * function set, so fail only on low multiset overlap. */
    uint64_t xs[510], ys[510];
    unsigned nx=0, ny=0;
    bool src_ended=false, dst_ended=false;
    for(unsigned j=2;j<512;j++) {
        if(src->len-(uint64_t)af<(j+1ULL)*8 || dst->len-(uint64_t)bf<(j+1ULL)*8){fprintf(stderr,"check_vtable: bounds exceeded at slot %u src=%llx dst=%llx\n",j,(unsigned long long)a,(unsigned long long)b);exit(1);}
        uint64_t x=u64(src->data+af+j*8),y=u64(dst->data+bf+j*8);
        if(!x) src_ended=true;
        if(!y) dst_ended=true;
        if(src_ended && dst_ended) break;
        if(!src_ended && nx<510) xs[nx++]=x;
        if(!dst_ended && ny<510) ys[ny++]=y;
        if(j==511) { fprintf(stderr,"Unterminated base vtable\n");exit(1); }
    }
    unsigned named=0,private=0,changed=0;
    uint64_t mapped[510];
    for(unsigned j=0;j<nx;j++) {
        uint64_t m=named_symbol(src,dst,xs[j]);
        if(m)named++;
        else { m=match_code(xs[j]);if(m)private++;else changed++; }
        mapped[j]=m;
    }
    /* Multiset overlap: each mapped src function should appear in the dst
     * table (with multiplicity, e.g. repeated __cxa_pure_virtual slots). */
    bool used[510]; memset(used,0,sizeof(used));
    unsigned hits=0;
    for(unsigned j=0;j<nx;j++) {
        if(!mapped[j]) continue;
        for(unsigned k=0;k<ny;k++) if(!used[k] && ys[k]==mapped[j]) { used[k]=true; hits++; break; }
    }
    unsigned resolvable=named+private;
    unsigned extra=0; for(unsigned k=0;k<ny;k++) if(!used[k]) extra++;
    printf("  Base ABI: src %u slots, dst %u slots, %u named, %u private matches, %u changed private implementations, multiset overlap %u/%u, %u extra dst slots\n",
           nx,ny,named,private,changed,hits,resolvable,extra);
    if(resolvable<8) { fprintf(stderr,"check_vtable: only %u resolvable slots (vtable src=%llx dst=%llx); mapping unproven\n",resolvable,(unsigned long long)a,(unsigned long long)b);exit(1); }
    if(hits*2<resolvable) {
        fprintf(stderr,"check_vtable: multiset overlap only %u/%u (vtable src=%llx dst=%llx); mapping likely wrong\n",
                hits,resolvable,(unsigned long long)a,(unsigned long long)b);
        exit(1);
    }
    if(hits<resolvable || nx!=ny)
        fprintf(stderr,"  Warning: vtable src=%llx dst=%llx evolved across versions (src %u slots, dst %u slots, %u/%u mapped functions present in dst)\n",
                (unsigned long long)a,(unsigned long long)b,nx,ny,hits,resolvable);
}

/* ---- vtable-alignment resolver (match_vtable) ----
 * Cross-version fixup for pointers that no exact method resolves: a dep
 * function (or a dep data-table entry) that only ever appears as a slot in
 * the dep's own __DATA_CONST/__DATA pointer tables (C++ vtables and similar
 * tables of kernel pointers). The table is identified in BOTH kernels by
 * runs of kernel pointers (words with the top 24 bits set, allowing up to
 * two consecutive zero words inside a run, minimum 8 words). Slots whose
 * values resolve by identity (bindings cache, exported symbol, exact code
 * window) are anchors; the dst run holding the anchor dst values in
 * increasing order gives the mapping, by interpolation between the nearest
 * anchors before/after the pointer's position, requiring the anchor gap to
 * be identical on both sides. Every candidate alignment across all runs
 * must agree on one dst value, otherwise the pointer stays unresolved:
 * a guess here would be a silently wrong vtable slot. Two cases:
 *  - the value IS a slot in a src run (code pointer): the answer is the dst
 *    run's slot VALUE at the interpolated index;
 *  - the value is an ADDRESS inside a src run (data-table entry): the
 *    answer is the dst run's ADDRESS at the interpolated index.
 * Verified against the prebuilt kc18 kernelcache (ground truth): the
 * Python prototype of this exact method resolved 90 of the 192 unresolved
 * pointers in verification A with 0 wrong (87 directly verified, 3 with no
 * available truth). A looser "global interpolation" variant resolved 109
 * but got 5 wrong, so it is deliberately NOT implemented here. */
struct vt_run {
    uint64_t vmaddr;
    uint32_t count;      /* words, including zero words inside the run */
    uint64_t *slots;     /* the words themselves */
    uint64_t *anchors;   /* per-slot resolved dst value, 0 if unresolvable */
    bool anchors_built;
    unsigned anchors_nbindings; /* nbindings at the last anchor build */
    /* First-occurrence index of each slot value in this run, open addressing. */
    uint64_t *idx_keys;
    int32_t *idx_vals;
    uint32_t idx_cap;
    bool idx_built;
};
struct vt_runset { struct vt_run *runs; unsigned n, cap; };
static struct vt_runset g_vt_runs[2][MAX_DEPS];
static bool g_vt_built[2][MAX_DEPS];

static bool vt_is_ptr(uint64_t v) { return v != 0 && (v >> 40) == 0xffffff; }

static void vt_add_run(struct vt_runset *set, uint64_t vmaddr, const uint64_t *words, uint32_t count) {
    if (set->n == set->cap) {
        set->cap = set->cap ? set->cap * 2 : 16;
        set->runs = realloc(set->runs, set->cap * sizeof(*set->runs));
    }
    struct vt_run *r = &set->runs[set->n++];
    r->vmaddr = vmaddr;
    r->count = count;
    r->slots = malloc(count * sizeof(uint64_t));
    memcpy(r->slots, words, count * sizeof(uint64_t));
    r->anchors = NULL;
    r->anchors_built = false;
    r->anchors_nbindings = 0;
    r->idx_keys = NULL;
    r->idx_vals = NULL;
    r->idx_cap = 0;
    r->idx_built = false;
}

static void build_vt_runs(struct kernel *k, struct dependency *dep, int which) {
    unsigned di = (unsigned)(dep - dependencies);
    if (di >= MAX_DEPS || g_vt_built[which][di]) return;
    g_vt_built[which][di] = true;
    struct vt_runset *set = &g_vt_runs[which][di];
    struct kext_info *img = &dep->image[which];
    for (int s = 0; s < img->nseg; s++) {
        struct seg_info *seg = &img->segs[s];
        if (strcmp(seg->name, "__DATA_CONST") && strcmp(seg->name, "__DATA")) continue;
        int64_t fo = vm_to_fileoff(k, seg->vmaddr);
        if (fo < 0 || seg->filesize < 64) continue;
        uint32_t nwords = (uint32_t)(seg->filesize / 8);
        uint64_t *words = malloc(nwords * sizeof(uint64_t));
        memcpy(words, k->data + fo, nwords * sizeof(uint64_t));
        uint32_t start = 0;
        bool in_run = false;
        unsigned zeros = 0;
        for (uint32_t i = 0; i <= nwords; i++) {
            bool ptr = i < nwords && vt_is_ptr(words[i]);
            bool zero = i < nwords && words[i] == 0;
            if (ptr) {
                if (!in_run) { start = i; in_run = true; }
                zeros = 0;
            } else if (zero && in_run && zeros < 2) {
                zeros++;
            } else {
                if (in_run && i - start >= 8)
                    vt_add_run(set, seg->vmaddr + (uint64_t)start * 8, words + start, i - start);
                in_run = false;
                zeros = 0;
            }
        }
        free(words);
    }
}

/* Resolve one table slot value by identity only, from bindings already
 * established during normal processing. Deliberately NOT named_symbol /
 * match_code here: fresh resolutions of the other ~190 slots in a table
 * are mostly generic kernel functions that occur in many tables, and they
 * make every repetitive dst table "match", which produces conflicting
 * candidates (measured: the Python prototype with the full binding set
 * resolves 90/192 with 0 wrong; adding fresh named-symbol anchors drops
 * it to 35 correct / 8 wrong). The sparse, specific anchor set is what
 * makes the alignment work, so match_vtable only runs in phase 2, after
 * the bindings cache is complete (see g_vtable_enabled). */
static uint64_t vt_anchor(struct kernel *src, struct kernel *dst, uint64_t value) {
    (void)src; (void)dst;
    if (!value) return 0;
    for (unsigned i = 0; i < nbindings; i++)
        if (bindings[i].src == value) return bindings[i].dst;
    return 0;
}

static void vt_build_anchors(struct kernel *src, struct kernel *dst, struct vt_run *r) {
    /* Anchors come from the bindings cache, which grows during phase 2 as
     * retries succeed. A run visited early must see bindings cached later,
     * or the claimed cascading breaks (stale cache, found 2026-12-29):
     * rebuild whenever nbindings has grown since the last build. */
    if (r->anchors_built && r->anchors_nbindings == nbindings) return;
    free(r->anchors);
    r->anchors = calloc(r->count, sizeof(uint64_t));
    for (uint32_t i = 0; i < r->count; i++)
        r->anchors[i] = vt_anchor(src, dst, r->slots[i]);
    r->anchors_built = true;
    r->anchors_nbindings = nbindings;
}

/* Local 64-bit hash (hash_u32 is defined later in the file). */
static uint32_t vt_hash64(uint64_t x) {
    uint32_t h = (uint32_t)(x >> 32) ^ (uint32_t)x;
    h ^= h >> 16; h *= 0x7feb352dU; h ^= h >> 15; h *= 0x846ca68bU; h ^= h >> 16;
    return h;
}

static int vt_find_in_run(struct vt_run *r, uint64_t v) {
    if (!r->idx_built) {
        r->idx_built = true;
        uint32_t cap = 16;
        while (cap < r->count * 2) cap <<= 1;
        r->idx_cap = cap;
        r->idx_keys = calloc(cap, sizeof(uint64_t));
        r->idx_vals = malloc(cap * sizeof(int32_t));
        for (uint32_t k = 0; k < cap; k++) r->idx_vals[k] = -1;
        for (uint32_t i = 0; i < r->count; i++) {
            uint64_t w = r->slots[i];
            if (!w) continue;
            uint32_t h = vt_hash64(w) & (cap - 1);
            while (r->idx_vals[h] >= 0) {
                if (r->idx_keys[h] == w) break;
                h = (h + 1) & (cap - 1);
            }
            if (r->idx_vals[h] < 0) { r->idx_keys[h] = w; r->idx_vals[h] = (int32_t)i; }
        }
    }
    if (!v) return -1;
    uint32_t h = vt_hash64(v) & (r->idx_cap - 1);
    while (r->idx_vals[h] >= 0) {
        if (r->idx_keys[h] == v) return r->idx_vals[h];
        h = (h + 1) & (r->idx_cap - 1);
    }
    return -1;
}

static uint64_t match_vtable(struct kernel *src, struct kernel *dst, struct dependency *dep, uint64_t value) {
    if (!dep) return 0;
    unsigned di = (unsigned)(dep - dependencies);
    if (di >= MAX_DEPS) return 0;
    build_vt_runs(src, dep, 0);
    build_vt_runs(dst, dep, 1);
    struct vt_runset *ss = &g_vt_runs[0][di], *ds = &g_vt_runs[1][di];
    uint64_t cand = 0;
    bool have = false, conflict = false;
    /* Failure diagnostics (KCTOOL_DEBUG_VTFAIL=1): track the furthest stage
     * reached, so unresolved values can be classified without guessing:
     * 0 norun, 1 fewanchors, 2 nodst, 3 unordered, 4 gap/extrap,
     * 5 conflict/range/zeroslot/nocorroboration. */
    int fail_stage = 0;
    const char *fail_why = "norun";
    unsigned fail_nanchors = 0, fail_npresent = 0;
    for (unsigned ri = 0; ri < ss->n; ri++) {
        struct vt_run *sr = &ss->runs[ri];
        long pos = -1;
        bool as_value = false;
        int at = vt_find_in_run(sr, value);
        if (at >= 0) { pos = at; as_value = true; }
        else if (value >= sr->vmaddr && value < sr->vmaddr + (uint64_t)sr->count * 8 &&
                 (value - sr->vmaddr) % 8 == 0) {
            pos = (long)((value - sr->vmaddr) / 8);
            as_value = false;
        }
        if (pos < 0) continue;
        vt_build_anchors(src, dst, sr);
        unsigned nanchors = 0;
        for (uint32_t i = 0; i < sr->count; i++) if (sr->anchors[i]) nanchors++;
        if (nanchors < 3) {
            if (fail_stage < 1) { fail_stage = 1; fail_why = "fewanchors"; fail_nanchors = nanchors; }
            continue;
        }
        for (unsigned rj = 0; rj < ds->n; rj++) {
            struct vt_run *dr = &ds->runs[rj];
            /* Anchors present in this dst run, in src order. */
            long *present_idx = malloc(sr->count * sizeof(long));
            long *present_pos = malloc(sr->count * sizeof(long));
            unsigned npresent = 0;
            for (uint32_t i = 0; i < sr->count; i++) {
                if (!sr->anchors[i]) continue;
                int j = vt_find_in_run(dr, sr->anchors[i]);
                if (j < 0) continue;
                present_idx[npresent] = (long)i;
                present_pos[npresent] = j;
                npresent++;
            }
            if (npresent < 3) {
                if (fail_stage < 2) { fail_stage = 2; fail_why = "nodst"; fail_npresent = npresent; }
                free(present_idx); free(present_pos); continue;
            }
            /* Anchor dst positions must be strictly increasing. A single
             * bad anchor used to veto the whole run (2026-12-29: duplicate
             * dst positions were then a genuine ambiguity, and 20 of the
             * 90 resolved values in A had come from such runs). But the
             * runs here carry tens to low-hundreds of anchors with at most
             * a few outliers (one duplicate dst slot from a src value
             * appearing twice, one reversed anchor from a wrong binding or
             * a coincidental second occurrence in the dst run) — in the
             * final gated runs the LIS fired on runs with 10-121 anchors
             * present (A) and 10-35 (B). Keep the longest strictly
             * increasing subsequence and drop the rest. Note the
             * interpolation below does NOT always bracket the target:
             * one-sided extrapolation (up to 8 slots) is allowed, and a
             * dropped anchor can compromise the competing alignment, so
             * a dropped anchor on its own does not guarantee the surviving
             * answer is right — the corroboration check below is the
             * guard for that case. */
            unsigned *lis_len = malloc(npresent * sizeof(unsigned));
            int *lis_prev = malloc(npresent * sizeof(int));
            unsigned lis_best = 0; int lis_end = -1;
            for (unsigned k = 0; k < npresent; k++) {
                lis_len[k] = 1; lis_prev[k] = -1;
                for (unsigned m = 0; m < k; m++) {
                    if (present_pos[m] < present_pos[k] && lis_len[m] + 1 > lis_len[k]) {
                        lis_len[k] = lis_len[m] + 1; lis_prev[k] = (int)m;
                    }
                }
                if (lis_len[k] > lis_best) { lis_best = lis_len[k]; lis_end = (int)k; }
            }
            if (lis_best < npresent) {
                /* A dropped anchor must be a NEAR miss: its (dst - src)
                 * offset may differ from the nearest kept anchor's offset
                 * by at most 8 slots (the same local scale as the
                 * extrapolation cap). A wild outlier (e.g. EmbeddedAudio
                 * src 363 -> dst 342, offset -21 against a +1 regime)
                 * is not a bad anchor to drop but a genuine reordering
                 * signal — or a badly wrong binding — and interpolating
                 * past it produced wrong answers (9 slots in A, all
                 * CS42L71Audio scratch). Refuse the run instead. This
                 * gate is a heuristic, not a discriminator: it removed 8
                 * of the 9 wrong ungated answers at the cost of 2 correct
                 * ones, and a passing ungated pair dropped an anchor with
                 * deviation 272 yet still gave a correct candidate — offset
                 * deviation does not separate good from bad repairs. */
                bool *in_lis = calloc(npresent, sizeof(bool));
                for (int cur = lis_end; cur >= 0; cur = lis_prev[cur]) in_lis[cur] = true;
                bool wild = false;
                for (unsigned k = 0; k < npresent && !wild; k++) {
                    if (in_lis[k]) continue;
                    long best_dist = -1, best_off = 0;
                    for (unsigned m = 0; m < npresent; m++) {
                        if (!in_lis[m]) continue;
                        long dist = present_idx[k] > present_idx[m] ?
                            present_idx[k] - present_idx[m] : present_idx[m] - present_idx[k];
                        if (best_dist < 0 || dist < best_dist) {
                            best_dist = dist;
                            best_off = present_pos[m] - present_idx[m];
                        }
                    }
                    long off = present_pos[k] - present_idx[k];
                    if (off - best_off > 8 || best_off - off > 8) wild = true;
                }
                /* Paired-move exemption (2027-01-01 audio graft, tightened
                 * after review): if the LIS drops exactly two anchors and
                 * they are adjacent in BOTH src and dst (so the same
                 * offset: a single contiguous block) and are bracketed by
                 * kept anchors on both sides, the pair is consistent with
                 * a small block of methods that moved together between
                 * versions -- proceed with the LIS subset. Source adjacency
                 * alone does not establish a moved block, and an
                 * unbracketed pair at a run edge would make the
                 * interpolation an extrapolation. A single dropped anchor,
                 * two non-adjacent ones, or a pair whose dst positions are
                 * not adjacent still refuses: in verification A the 8 wrong
                 * ungated answers came from pairs with 1 dropped anchor
                 * (dev 21) or 2 non-adjacent dropped anchors (dev 271),
                 * and A has zero events with exactly-2-adjacent dropped
                 * anchors, so this exemption changes nothing in A and
                 * nothing in B (no gate events). The gap, extrapolation,
                 * corroboration and cross-run agreement checks below still
                 * guard the interpolated answer. This remains a heuristic:
                 * the accepted bindings have no independent ground truth. */
                if (wild) {
                    unsigned ndropped = 0;
                    long first_idx = -1, second_idx = -1, first_pos = -1, second_pos = -1;
                    bool kept_below = false, kept_above = false;
                    for (unsigned k = 0; k < npresent; k++) {
                        if (in_lis[k]) {
                            if (ndropped == 0) kept_below = true;
                            else if (ndropped == 2) kept_above = true;
                            continue;
                        }
                        if (ndropped == 0) { first_idx = present_idx[k]; first_pos = present_pos[k]; }
                        else if (ndropped == 1) { second_idx = present_idx[k]; second_pos = present_pos[k]; }
                        ndropped++;
                    }
                    if (ndropped == 2 && second_idx - first_idx == 1 &&
                        first_pos >= 0 && second_pos - first_pos == 1 &&
                        kept_below && kept_above)
                        wild = false;
                }
                free(in_lis);
                if (wild) {
                    if (fail_stage < 3) { fail_stage = 3; fail_why = "unordered"; }
                    free(lis_len); free(lis_prev);
                    free(present_idx); free(present_pos); continue;
                }
                long *f_idx = malloc(lis_best * sizeof(long));
                long *f_pos = malloc(lis_best * sizeof(long));
                int *stack = malloc(lis_best * sizeof(int));
                unsigned sn = 0, fn = 0;
                for (int cur = lis_end; cur >= 0; cur = lis_prev[cur]) stack[sn++] = cur;
                for (unsigned t = 0; t < sn; t++) {
                    int cur = stack[sn - 1 - t];
                    f_idx[fn] = present_idx[cur]; f_pos[fn] = present_pos[cur]; fn++;
                }
                free(stack);
                if (getenv("KCTOOL_DEBUG_VTFAIL"))
                    fprintf(stderr, "vtunord-fix: %llx dep=%s npresent=%u kept=%u\n",
                            (unsigned long long)value, dep->name, npresent, lis_best);
                free(present_idx); free(present_pos);
                present_idx = f_idx; present_pos = f_pos;
                npresent = lis_best;
            }
            free(lis_len); free(lis_prev);
            if (npresent < 3) {
                if (fail_stage < 2) { fail_stage = 2; fail_why = "nodst"; fail_npresent = npresent; }
                free(present_idx); free(present_pos); continue;
            }
            long bi = -1, bp = -1, ai = -1, ap = -1;
            for (unsigned k = 0; k < npresent; k++) {
                if (present_idx[k] < pos) { bi = present_idx[k]; bp = present_pos[k]; }
                if (present_idx[k] > pos && ai < 0) { ai = present_idx[k]; ap = present_pos[k]; }
            }
            long di2 = -1;
            if (bi >= 0 && ai >= 0) {
                if (ap - bp != ai - bi) {
                    if (fail_stage < 4) { fail_stage = 4; fail_why = "gap"; }
                    free(present_idx); free(present_pos); continue;
                }
                di2 = bp + (pos - bi);
            } else if (bi >= 0) {
                /* Unbracketed extrapolation: gate the distance from the
                 * nearest anchor (<= 8 slots, one minimum run length).
                 * The v5 prototype extrapolated without any bound; that is
                 * guessing when the target sits far outside the anchor
                 * span, so it is capped here. */
                if (pos - bi > 8) {
                    if (fail_stage < 4) { fail_stage = 4; fail_why = "extrap"; }
                    free(present_idx); free(present_pos); continue;
                }
                di2 = bp + (pos - bi);
            } else if (ai >= 0) {
                if (ai - pos > 8) {
                    if (fail_stage < 4) { fail_stage = 4; fail_why = "extrap"; }
                    free(present_idx); free(present_pos); continue;
                }
                di2 = ap - (ai - pos);
            } else { free(present_idx); free(present_pos); continue; }
            free(present_idx); free(present_pos);
            if (di2 < 0 || di2 >= (long)dr->count) {
                if (fail_stage < 5) { fail_stage = 5; fail_why = "range"; }
                continue;
            }
            uint64_t c = as_value ? dr->slots[di2] : dr->vmaddr + (uint64_t)di2 * 8;
            if (!c) {
                if (fail_stage < 5) { fail_stage = 5; fail_why = "zeroslot"; }
                continue;
            }
            /* Corroboration (2027-01-01 review): the candidate must land in
             * the same dependency as the source value. A true translation
             * stays in the same kext; the +3728 wrong binding
             * (0xfffffff005bb1098, IOAudio2Family) passed every earlier
             * check while pointing into a different kext than the source
             * pointer (AppleARMIISAudio). A candidate without that
             * corroboration is not a translation — abstain. */
            if (dependency_for_dst(c) != dep) {
                if (fail_stage < 5) { fail_stage = 5; fail_why = "nocorroboration"; }
                continue;
            }
            if (!have) { cand = c; have = true; }
            else if (cand != c) conflict = true;
        }
    }
    if (have && !conflict && cand) {
        if (getenv("KCTOOL_DEBUG_VT")) fprintf(stderr, "vt: %llx -> %llx (%s)\n",
                (unsigned long long)value, (unsigned long long)cand, dep->name);
        printf("  Vtable-aligned binding %llx -> %llx (%s)\n",
               (unsigned long long)value, (unsigned long long)cand, dep->name);
        return cand;
    }
    if (getenv("KCTOOL_DEBUG_VTFAIL")) {
        if (conflict && fail_stage < 5) { fail_stage = 5; fail_why = "conflict"; }
        fprintf(stderr, "vtfail: %llx dep=%s stage=%d %s nanchors=%u npresent=%u\n",
                (unsigned long long)value, dep->name, fail_stage, fail_why,
                fail_nanchors, fail_npresent);
    }
    return 0;
}

static uint64_t resolve_private(struct kernel *src,struct kernel *dst,uint64_t value,unsigned depth) {
    for(unsigned i=0;i<nbindings;i++)if(bindings[i].src==value)return bindings[i].dst;
    if(depth>3)return 0;
    uint64_t result=named_symbol(src,dst,value);
    if(!result)result=match_code(value);
    struct dependency *dep=dependency_for(value);
    if(!result)result=match_function(src,dst,dep,value);
    struct code_image *ac=dep?dep->code:NULL;
    struct kext_info *ap=dep?dep->image:NULL;
    bool in_data=false;
    for(int j=0;ap && j<ap[0].nseg;j++)if(strcmp(ap[0].segs[j].name,"__TEXT_EXEC") &&
        value>=ap[0].segs[j].vmaddr && value-ap[0].segs[j].vmaddr<ap[0].segs[j].filesize)in_data=true;
    if(!result && in_data) {
        for(size_t j=0;j+1<ac[0].count;j++) {
            if(!pagepair(ac[0].raw[j],ac[0].raw[j+1]) || pair_target(&ac[0],j)!=value)continue;
            uint64_t pc=match_code(ac[0].base+j*4); if(!pc)continue;
            size_t dj=(pc-ac[1].base)/4;
            if(dj+1>=ac[1].count || !pagepair(ac[1].raw[dj],ac[1].raw[dj+1]))continue;
            agree(&result,pair_target(&ac[1],dj));
        }
        /* Metaclass reference records: [private metaclass, exported base class]. */
        int64_t fo=vm_to_fileoff(src,value);
        if(!result && fo>=0 && src->len-(uint64_t)fo>=32) {
            uint64_t first=u64(src->data+fo),second=u64(src->data+fo+8);
            uint64_t base=named_symbol(src,dst,second);
            if(first && base && !u64(src->data+fo+16) && !u64(src->data+fo+24)) {
                uint64_t meta=resolve_private(src,dst,first,depth+1);
                if(meta)for(int j=0;j<ap[1].nseg;j++) {
                    struct seg_info *seg=&ap[1].segs[j];
                    if(strcmp(seg->name,"__DATA_CONST"))continue;
                    int64_t df=vm_to_fileoff(dst,seg->vmaddr);if(df<0)continue;
                    for(uint64_t n=0;n+32<=seg->filesize;n+=8)
                        if(u64(dst->data+df+n)==meta && u64(dst->data+df+n+8)==base &&
                           !u64(dst->data+df+n+16) && !u64(dst->data+df+n+24))agree(&result,seg->vmaddr+n);
                }
            }
            /* Itanium ABI vtable header: two zero words followed by its address
             * point. Only map the header if an actual code xref maps +16. */
            if(!result && !first && !second && u64(src->data+fo+16)) {
                uint64_t point=resolve_private(src,dst,value+16,depth+1);
                int64_t df=point ? vm_to_fileoff(dst,point-16):-1;
                if(df>=0 && !u64(dst->data+df) && !u64(dst->data+df+8))result=point-16;
            }
        }
    }
    /* Vtable alignment only runs in phase 2 (g_vtable_enabled), when the
     * bindings cache is complete: its anchors must be the sparse, specific
     * bindings established during normal processing (see vt_anchor).
     * It runs AFTER the exact in_data checks above: interpolation must not
     * preempt an exact ADRP-xref / metaclass / vtable-header hit (before
     * 2026-12-29 it ran first and hijacked 0xfffffff007b26a98, a value not
     * even in the baseline unresolved set). */
    if(!result && g_vtable_enabled)result=match_vtable(src,dst,dep,value);
    if(result && in_data) {
        int64_t sf=vm_to_fileoff(src,value),df=vm_to_fileoff(dst,result);
        if(sf<0 || df<0){fprintf(stderr,"resolve_private: vm_to_fileoff failed src=%llx dst=%llx (sf=%lld df=%lld)\n",(unsigned long long)value,(unsigned long long)result,(long long)sf,(long long)df);exit(1);}
        if(src->len-(uint64_t)sf>=32 && dst->len-(uint64_t)df>=32) {
            if(!u64(src->data+sf) && !u64(src->data+sf+8) && u64(src->data+sf+16))
                check_vtable(src,dst,value,result);
            else if(u64(src->data+sf) && named_symbol(src,dst,u64(src->data+sf+8)) &&
                    !u64(src->data+sf+16) && !u64(src->data+sf+24))
                check_vtable(src,dst,value+16,result+16);
        }
    }
    if(result) {
        if(nbindings==4096){fprintf(stderr,"Too many private bindings\n");exit(1);}
        bindings[nbindings].src=value;bindings[nbindings++].dst=result;
        printf("  Private binding %llx -> %llx\n",(unsigned long long)value,(unsigned long long)result);
    }
    return result;
}

/* ---- Phase-2 deferred fixups ----
 * match_vtable needs the complete bindings cache (see vt_anchor), so
 * pointers it could resolve are deferred during the graft loop (phase 1)
 * and retried after all kexts are placed (phase 2). Two kinds:
 *  - kind 0: a KASLR-tracked pointer slot (fixup_pointers): rewrite 8 bytes
 *    at out_fo.
 *  - kind 1/2/3: a PC-relative instruction (fixup_instructions): re-encode
 *    the ADRP pair (kind 1, aux_fo = consumer file offset), ADR (kind 2),
 *    or B/BL/CBZ/TBZ (kind 3, aux = bits/field) at out_fo, with npc the
 *    instruction's new VA. */
static bool g_defer_unresolved = false;
static uint64_t g_last_failed = 0;
struct deferred_fix {
    uint64_t out_fo, src_value, npc, aux_fo;
    int kind;            /* 0 = pointer slot, 1 = ADRP pair, 2 = ADR, 3 = branch */
    int aux_scale;       /* ADRP: consumer scale */
    bool aux_is_add;     /* ADRP: consumer is ADD */
    unsigned aux_bits, aux_field; /* branch: encode width/field */
    bool resolved;           /* set by retry_deferred */
    char kext[256];
};
static struct deferred_fix g_deferred[8192];
static unsigned g_ndeferred;
static void record_deferred(uint64_t out_fo, uint64_t src_value, uint64_t npc,
                            int kind, const char *kext) {
    if (g_ndeferred == 8192) { fprintf(stderr, "Too many deferred fixups\n"); exit(1); }
    struct deferred_fix *d = &g_deferred[g_ndeferred++];
    memset(d, 0, sizeof(*d));
    d->out_fo = out_fo; d->src_value = src_value; d->npc = npc; d->kind = kind;
    snprintf(d->kext, sizeof(d->kext), "%s", kext);
}

/* Resolve by identity, never by nearest-symbol guesses or one global delta. */
static uint64_t translate(struct kernel *src, struct kernel *dst,
                          struct kext_info *ki, struct placement *pl, uint64_t value) {
    g_last_failed = 0;
    for (int i = 0; i < ki->nseg; i++) {
        struct seg_info *s = &ki->segs[i];
        uint64_t base = placed_base(s->name, pl);
        if (base && value >= s->vmaddr && value - s->vmaddr < s->vmsize)
            return base + value - s->vmaddr;
    }
    uint64_t exported = named_symbol(src,dst,value);
    if (exported) return exported;
    uint64_t private_value = resolve_private(src,dst,value,0);
    if (private_value) return private_value;
    /* Phase 1 of the graft loop defers the failure to the phase-2 retry
     * (vtable alignment with the complete bindings cache). The caller
     * records the slot/instruction; g_last_failed carries the value. */
    g_last_failed = value;
    if (g_defer_unresolved) return 0;
    /* Diagnostic escape hatch: KCTOOL_ALLOW_UNRESOLVED=1 logs the failure and
     * substitutes 0 instead of aborting. The output is then INVALID (zeroed
     * pointers) and is only useful for counting/characterising failures. */
    if (getenv("KCTOOL_ALLOW_UNRESOLVED")) {
        fprintf(stderr, "UNRESOLVED %llx in %s (substituting 0; output invalid)\n",
                (unsigned long long)value, ki->bundle_id);
        return 0;
    }
    fprintf(stderr, "Unresolved source address %llx in %s; refusing output\n",
            (unsigned long long)value, ki->bundle_id);
    exit(1);
}

static int64_t sign_extend(uint64_t n, unsigned bits) {
    return (int64_t)(n ^ (1ULL << (bits - 1))) - (int64_t)(1ULL << (bits - 1));
}
static uint32_t read32(const uint8_t *p) { uint32_t n; memcpy(&n,p,4); return n; }
static void write32(uint8_t *p, uint32_t n) { memcpy(p,&n,4); }
static uint32_t encode_delta(uint32_t ins, int64_t delta, unsigned bits,
                             unsigned shift, unsigned field) {
    int64_t unit = 1LL << shift;
    if (delta % unit || delta / unit < -(1LL << (bits - 1)) ||
        delta / unit >= (1LL << (bits - 1))) {
        fprintf(stderr, "PC-relative relocation out of range/alignment\n"); exit(1);
    }
    uint32_t mask = ((1U << bits) - 1);
    return (ins & ~(mask << field)) | (((uint32_t)(delta / unit) & mask) << field);
}

/* Classify an ADRP consumer word. Returns the immediate scale (0 = byte /
 * unscaled (ADD, LDRB/STRB), 1 = half, 2 = word/single, 3 = double,
 * 4 = quad) or -1 if the word does not consume the ADRP register `rd` as
 * its base register. ADD needs Rn == rd (Rd may differ); loads/stores need
 * Rn == rd (Rt may differ). LDUR/STUR are deliberately excluded: their
 * immediate is an unscaled imm9 in a different field, and none occur as
 * ADRP consumers in the 13 donor kexts. */
static int adrp_consumer_scale(uint32_t next, uint32_t rd) {
    if (((next >> 5) & 31) != rd) return -1;
    uint32_t top = next & 0xffc00000;
    if (top == 0x91000000 || top == 0x11000000) return 0; /* ADD imm 64/32 */
    switch (top) {
    case 0xf9400000: case 0xf9000000: return 3; /* LDR/STR x */
    case 0xb9400000: case 0xb9000000: return 2; /* LDR/STR w */
    case 0xb9800000: return 2; /* LDRSW */
    case 0x39400000: case 0x39000000: return 0; /* LDRB/STRB */
    case 0x79400000: case 0x79000000: return 1; /* LDRH/STRH */
    default: break;
    }
    /* SIMD&FP LDR/STR (unsigned offset): size in bits[31:30], Q in bit 23,
     * load bit 22. Covers B/H/S/D/Q. */
    if ((next & 0x3f000000) == 0x3d000000) {
        if ((next >> 23) & 1) return 4; /* Q */
        return (next >> 30) & 3; /* B=0 H=1 S=2 D=3 */
    }
    return -1;
}
/* New-PC of a consumer already rewritten by a delayed ADRP fixup; the main
 * scan must not overwrite it when it reaches that instruction. */
uint64_t g_skip_consumer;

/* Supported ADRP pairs consume/overwrite the page register immediately.
 * Reject unfamiliar sequences rather than silently emitting broken code. */
static void fixup_instructions(uint8_t *out, struct kernel *src, struct kernel *dst,
                               struct kext_info *ki, struct placement *pl) {
    unsigned pairs = 0, relatives = 0;
    for (int si = 0; si < ki->nseg; si++) {
        struct seg_info *s = &ki->segs[si];
        if (strcmp(s->name,"__TEXT_EXEC")) continue;
        int64_t sf = vm_to_fileoff(src,s->vmaddr);
        for (uint64_t i = 0; i + 4 <= s->filesize; i += 4) {
            uint32_t w = read32(src->data + sf + i), patched = w;
            uint64_t pc = s->vmaddr + i, npc = pl->texec_vm + i;
            if (npc == g_skip_consumer) { g_skip_consumer = 0; continue; }
            if ((w & 0x9f000000) == 0x90000000) {
                /* ADRP: find its consumer. Usually adjacent, but the
                 * compiler may hoist it past a conditional branch or a
                 * couple of unrelated instructions (3 cases in the 13
                 * donor kexts); look ahead up to 8 instructions. Stop the
                 * search at an unconditional branch/return/call or at
                 * anything that overwrites the ADRP register. A word with
                 * no consumer is data that merely looks like ADRP: copy it
                 * verbatim and log it. */
                uint32_t rd = w & 31;
                int scale = -1, cons_off = -1;
                for (int look = 0; look < 8 && i + 4 + (uint64_t)look * 4 + 4 <= s->filesize; look++) {
                    uint32_t cand = read32(src->data + sf + i + 4 + (uint64_t)look * 4);
                    int sc = adrp_consumer_scale(cand, rd);
                    if (sc >= 0) { scale = sc; cons_off = look; break; }
                    if ((cand & 0xfc000000) == 0x14000000 || (cand & 0xfc000000) == 0x94000000 ||
                        (cand & 0xfffffc1f) == 0xd65f0000 || (cand & 0xfffffc1f) == 0xd61f0000) break;
                    if ((cand & 0x9f000000) == 0x90000000 || (cand & 0x9f000000) == 0x10000000) break;
                    if ((((cand & 0x7f800000) == 0x52800000 || (cand & 0x7f800000) == 0x72800000 ||
                          (cand & 0x7f800000) == 0x12800000)) && (cand & 31) == rd) break;
                }
                if (scale < 0) {
                    fprintf(stderr, "  ADRP at %llx has no consumer; treated as data\n", (unsigned long long)pc);
                    write32(out + pl->texec_fo + i, w);
                    continue;
                }
                uint64_t ci = i + 4 + (uint64_t)cons_off * 4;
                uint32_t next = read32(src->data + sf + ci);
                int64_t imm = sign_extend(((w >> 5 & 0x7ffff) << 2) | (w >> 29 & 3), 21);
                bool is_add = (next & 0xffc00000) == 0x91000000 || (next & 0xffc00000) == 0x11000000;
                uint64_t target = (pc & ~4095ULL) + imm * 4096 +
                    ((next >> 10 & 4095) << (is_add ? 0 : scale));
                uint64_t mapped = translate(src, dst, ki, pl, target);
                if (!mapped && g_last_failed) {
                    /* Phase 1: record for the phase-2 retry; keep the
                     * original words for now (the consumer must still be
                     * skipped in the scan, as in the relocated path). */
                    record_deferred(pl->texec_fo + i, target, npc, 1, ki->bundle_id);
                    struct deferred_fix *dd = &g_deferred[g_ndeferred - 1];
                    dd->aux_fo = pl->texec_fo + ci;
                    dd->aux_scale = scale;
                    dd->aux_is_add = is_add;
                    write32(out + pl->texec_fo + i, w);
                    write32(out + pl->texec_fo + ci, next);
                    if (cons_off == 0) { i += 4; continue; }
                    g_skip_consumer = pl->texec_vm + ci;
                    continue;
                }
                int64_t pages = ((int64_t)(mapped & ~4095ULL) - (int64_t)(npc & ~4095ULL)) / 4096;
                if (pages < -(1 << 20) || pages >= (1 << 20) || (scale && (mapped & ((1ULL << scale) - 1)))) {
                    fprintf(stderr, "Unencodable ADRP target at %llx\n", (unsigned long long)pc); exit(1);
                }
                uint32_t imm21 = (uint32_t)pages & 0x1fffff;
                uint32_t patched = (w & ~0x60ffffe0U) | ((imm21 & 3) << 29) | ((imm21 >> 2) << 5);
                write32(out + pl->texec_fo + i, patched);
                uint32_t new_next = (next & ~(4095U << 10)) |
                    (((mapped & 4095) >> (is_add ? 0 : scale)) << 10);
                write32(out + pl->texec_fo + ci, new_next);
                if (cons_off == 0) { pairs++; i += 4; continue; }
                g_skip_consumer = pl->texec_vm + ci;
                pairs++;
                continue;
            }
            if ((w & 0x9f000000) == 0x10000000) {
                int64_t imm = sign_extend(((w >> 5 & 0x7ffff) << 2) | (w >> 29 & 3),21);
                uint64_t tgt = translate(src,dst,ki,pl,pc + imm);
                if (!tgt && g_last_failed) {
                    record_deferred(pl->texec_fo + i, pc + imm, npc, 2, ki->bundle_id);
                    write32(out + pl->texec_fo + i, w);
                    continue;
                }
                int64_t delta = (int64_t)tgt - (int64_t)npc;
                if (delta < -(1<<20) || delta >= (1<<20)) { fprintf(stderr,"ADR out of range\n"); exit(1); }
                uint32_t im = (uint32_t)delta & 0x1fffff;
                patched = (w & ~0x60ffffe0U) | ((im & 3) << 29) | ((im >> 2) << 5);
                relatives++;
            } else {
                unsigned bits = 0, field = 0;
                if ((w & 0x7c000000) == 0x14000000) bits = 26;
                else if ((w & 0xff000010) == 0x54000000 ||
                         (w & 0x7e000000) == 0x34000000 ||
                         (w & 0x3b000000) == 0x18000000) { bits = 19; field = 5; }
                else if ((w & 0x7e000000) == 0x36000000) { bits = 14; field = 5; }
                if (bits) {
                    int64_t off = sign_extend((w >> field) & ((1U << bits)-1),bits)*4;
                    uint64_t mapped = translate(src,dst,ki,pl,pc + off);
                    if (!mapped && g_last_failed) {
                        record_deferred(pl->texec_fo + i, pc + off, npc, 3, ki->bundle_id);
                        struct deferred_fix *dd = &g_deferred[g_ndeferred - 1];
                        dd->aux_bits = bits; dd->aux_field = field;
                        write32(out + pl->texec_fo + i, w);
                        continue;
                    }
                    patched = encode_delta(w,(int64_t)mapped-(int64_t)npc,bits,2,field);
                    relatives++;
                }
            }
            write32(out + pl->texec_fo + i,patched);
        }
    }
    printf("  Relocated %u ADRP pairs and %u other PC-relative instructions\n",pairs,relatives);
}

/* Iterate relocation records, including pointers aligned to four bytes. */
static int fixup_pointers(uint8_t *out, struct kernel *src_k, struct kernel *dst_k,
                          struct kext_info *ki, struct placement *pl,
                          struct kaslr_table *src_kt, struct kaslr_table *dst_kt,
                          uint64_t arm_platform_delta,
                          uint32_t **new_kaslr_offsets, int *new_kaslr_count) {
    (void)arm_platform_delta;
    *new_kaslr_count = 0;
    *new_kaslr_offsets = malloc((src_kt->count + 1ULL) * sizeof(uint32_t));
    for (uint32_t r = 0; r < src_kt->count; r++) {
        uint64_t loc = src_kt->prelink_text_base + src_kt->offsets[r];
        for (int i = 0; i < ki->nseg; i++) {
            struct seg_info *s = &ki->segs[i];
            uint64_t base = placed_base(s->name,pl), fo = 0;
            if (!base || loc < s->vmaddr || loc - s->vmaddr + 8 > s->filesize) continue;
            if (!strcmp(s->name,"__DATA")) fo = pl->data_fo;
            else if (!strcmp(s->name,"__DATA_CONST")) fo = pl->dconst_fo;
            else if (!strcmp(s->name,"scratch")) fo = pl->scratch_fo;
            else { fprintf(stderr,"Unexpected relocation in %s\n",s->name); exit(1); }
            uint64_t off = loc - s->vmaddr, ptr;
            int64_t sf = vm_to_fileoff(src_k,loc);
            if (getenv("KCTOOL_DEBUG_FP")) fprintf(stderr, "fp: %s seg=%s loc=%llx sf=%lld\n", ki->bundle_id, s->name, (unsigned long long)loc, (long long)sf);
            if (sf < 0) { fprintf(stderr, "fixup_pointers: slot %llx in %s has no file backing; refusing output\n", (unsigned long long)loc, ki->bundle_id); exit(1); }
            memcpy(&ptr,src_k->data + sf,8);
            uint64_t src_ptr = ptr;
            ptr = translate(src_k,dst_k,ki,pl,ptr);
            if (!ptr && g_last_failed) {
                /* Phase 1: record for the phase-2 retry (vtable alignment
                 * with the complete bindings cache). 0 stays for now. */
                record_deferred(fo + off, src_ptr, 0, 0, ki->bundle_id);
            }
            memcpy(out + fo + off,&ptr,8);
            (*new_kaslr_offsets)[(*new_kaslr_count)++] = (uint32_t)(base+off-dst_kt->prelink_text_base);
        }
    }
    return *new_kaslr_count;
}

/* Fix kmod_info structure */
static void fixup_kmod_info(uint8_t *out, uint64_t kmod_fo, struct placement *pl,
                            uint64_t old_text_vm, uint64_t old_text_exec_vm,
                            uint64_t text_size)
{
    (void)old_text_vm; (void)old_text_exec_vm; (void)text_size;
    /* kmod_info.address = kext __TEXT base */
    memcpy(out + kmod_fo + KMOD_ADDR_OFF, &pl->text_vm, 8);

    /* kmod_info.size stays the same (total kext size, doesn't change) */

    /* kmod_info.start and stop are function pointers into __TEXT_EXEC,
       they're KASLR-tracked and handled by the pointer fixup */
}

/* ---- PRELINK_INFO plist manipulation ---- */

/* XML fragments here use Apple's serialized plist grammar (ID/IDREF).
 * Expand donor references before insertion to avoid colliding with receiver IDs. */
static const char *xml_end(const char *start) {
    char tag[64]; size_t n = 0;
    const char *p = start + 1;
    while (*p && *p != '>' && *p != ' ' && *p != '/' && n < sizeof(tag)-1) tag[n++] = *p++;
    tag[n] = 0;
    const char *gt = strchr(p,'>');
    if (!n || !gt) { fprintf(stderr,"Invalid plist XML element\n"); exit(1); }
    if (gt[-1] == '/') return gt+1;
    int depth = 1; p = gt+1;
    while ((p = strchr(p,'<'))) {
        bool close = p[1]=='/'; const char *name = p+1+close;
        if (!strncmp(name,tag,n) && (name[n]=='>' || name[n]==' ' || name[n]=='/')) {
            const char *e = strchr(name,'>');
            if (!e) break;
            if (close) depth--; else if (e[-1]!='/') depth++;
            if (!depth) return e+1;
        }
        p++;
    }
    fprintf(stderr,"Unterminated plist element\n"); exit(1);
}
static char *extract_kext_dict(const char *plist, const char *bundle_id) {
    char needle[512]; snprintf(needle,sizeof(needle),"<key>CFBundleIdentifier</key><string>%s</string>",bundle_id);
    /* A bundle ID also occurs inside other kexts' IOKitPersonalities /
     * OSBundleLibraries references. Only the top-level entry counts: the
     * CFBundleIdentifier key directly inside a depth-2 dict (outer plist
     * dict = 1, _PrelinkInfoDictionary entry = 2). */
    const char *search = plist;
    const char *match;
    while ((match = strstr(search, needle))) {
        const char *stack[128]; int depth = 0;
        for (const char *p=plist; p<match; p++) {
            if (!strncmp(p,"<dict>",6)) { if (depth==128) exit(1); stack[depth++]=p; }
            else if (!strncmp(p,"</dict>",7)) { if (depth>0) depth--; }
        }
        if (depth == 2) {
            const char *start = stack[depth-1], *end=xml_end(start);
            size_t size=end-start; char *out=malloc(size+1);
            memcpy(out,start,size); out[size]=0; return out;
        }
        search = match + 1;
    }
    return NULL;
}
static char *expand_xml(const char *fragment, const char *source, int depth) {
    if (depth > 32) { fprintf(stderr,"Cyclic plist reference\n"); exit(1); }
    size_t cap=1024, n=0; char *result=malloc(cap);
    for (const char *p=fragment; *p;) {
        const char *end=p+1; char *owned=NULL; const char *chunk=p; size_t count=1;
        if (*p=='<') {
            const char *gt=strchr(p,'>'); if (!gt) exit(1);
            const char *ref=strstr(p," IDREF=\"");
            if (ref && ref<gt) {
                const char *id=ref+8, *q=strchr(id,'"');
                char needle[128]; if (!q || q-id>80) exit(1);
                snprintf(needle,sizeof(needle)," ID=\"%.*s\"",(int)(q-id),id);
                const char *def=strstr(source,needle); if (!def) { fprintf(stderr,"Missing XML ID\n"); exit(1); }
                while (def>source && *def!='<') def--;
                const char *de=xml_end(def); char *tmp=malloc(de-def+1);
                memcpy(tmp,def,de-def); tmp[de-def]=0;
                owned=expand_xml(tmp,source,depth+1); free(tmp);
                chunk=owned; count=strlen(owned); end=xml_end(p);
            } else {
                const char *id=strstr(p," ID=\"");
                end=gt+1;
                if (id && id<gt) {
                    const char *q=strchr(id+5,'"'); if (!q || q>gt) exit(1);
                    owned=malloc(end-p+1); size_t head=id-p;
                    memcpy(owned,p,head); memcpy(owned+head,q+1,end-q-1);
                    count=head+end-q-1; owned[count]=0; chunk=owned;
                } else count=end-p;
            }
        }
        if (n+count+1>cap) { cap=(n+count+1)*2; result=realloc(result,cap); }
        memcpy(result+n,chunk,count); n+=count; free(owned); p=end;
    }
    result[n]=0; return result;
}
static char *set_xml_address(char *entry,const char *key,uint64_t address) {
    char needle[128]; snprintf(needle,sizeof(needle),"<key>%s</key>",key);
    char *p=strstr(entry,needle); if (!p) { fprintf(stderr,"Missing %s\n",key); exit(1); }
    p+=strlen(needle); while (*p==' '||*p=='\n'||*p=='\t') p++;
    const char *end=xml_end(p); char value[128];
    int n=snprintf(value,sizeof(value),"<integer size=\"64\">0x%llx</integer>",(unsigned long long)address);
    size_t head=p-entry, tail=strlen(end);
    char *out=malloc(head+n+tail+1); memcpy(out,entry,head); memcpy(out+head,value,n);
    memcpy(out+head+n,end,tail+1); free(entry); return out;
}

/* Universal wrappers use big-endian fat_arch records. Mach-O offsets inside
 * an architecture are relative to its slice, so normalize the donor before
 * reading segments, symbols or prelink metadata. */
static uint32_t be32(const uint8_t *p) {
    return (uint32_t)p[0]<<24 | (uint32_t)p[1]<<16 | (uint32_t)p[2]<<8 | p[3];
}
static uint64_t be64(const uint8_t *p) { return (uint64_t)be32(p)<<32 | be32(p+4); }
static void select_source_slice(struct kernel *k) {
    if(k->len<8)return;
    uint32_t magic=be32(k->data);
    if(magic!=0xcafebabe && magic!=0xcafebabf)return;
    uint32_t count=be32(k->data+4),stride=magic==0xcafebabf?32:20;
    if(!count || count>(k->len-8)/stride) { fprintf(stderr,"Invalid universal donor table\n");exit(1); }
    uint64_t offset=0,size=0;unsigned matches=0;
    for(uint32_t i=0;i<count;i++) {
        const uint8_t *arch=k->data+8+(uint64_t)i*stride;
        uint64_t a=stride==32?be64(arch+8):be32(arch+8);
        uint64_t n=stride==32?be64(arch+16):be32(arch+12);
        if(a<8+(uint64_t)count*stride || a>k->len || n>k->len-a) {
            fprintf(stderr,"Invalid universal donor slice bounds\n");exit(1);
        }
        /* These receivers are plain arm64, not arm64e/PAC. */
        if(be32(arch)==0x100000c && (be32(arch+4)&0xffffff)==0) {offset=a;size=n;matches++;}
    }
    if(matches!=1 || size<32) { fprintf(stderr,"Need exactly one plain arm64 donor slice\n");exit(1); }
    uint8_t *slice=malloc((size_t)size);if(!slice)exit(1);
    memcpy(slice,k->data+offset,(size_t)size);free(k->data);k->data=slice;k->len=(size_t)size;
    printf("Selected arm64 donor slice: %llu bytes at wrapper offset %llu\n",(unsigned long long)size,(unsigned long long)offset);
}

/* ---- kctool helpers ---- */

static uint64_t align_up_u64(uint64_t v, uint64_t a) { return (v + a - 1) & ~(a - 1); }

/* Read a targets file: one bundle ID per line, '#' comments, blank lines skipped. */
static char (*read_targets(const char *path, int *out_count))[256] {
    FILE *f = fopen(path, "r");
    if (!f) { perror(path); exit(1); }
    char (*list)[256] = malloc(MAX_KEXTS * sizeof(*list));
    int n = 0;
    char line[512];
    while (fgets(line, sizeof(line), f)) {
        char *p = line;
        while (*p == ' ' || *p == '\t') p++;
        if (*p == '#' || *p == '\n' || *p == '\r' || *p == 0) continue;
        char *e = p + strlen(p);
        while (e > p && (e[-1] == '\n' || e[-1] == '\r' || e[-1] == ' ' || e[-1] == '\t')) *--e = 0;
        if (!*p) continue;
        if (n == MAX_KEXTS) { fprintf(stderr, "Too many targets\n"); exit(1); }
        snprintf(list[n], 256, "%s", p);
        n++;
    }
    fclose(f);
    *out_count = n;
    return list;
}

struct target {
    char bundle_id[256];
    char short_name[64];
    bool codeless;
    struct kext_info ki;
    char *expanded;   /* donor dict, IDREF-expanded, before address rewrite */
    char *entry;      /* final entry text with addresses rewritten */
    struct placement pl;
};

/* Collect all bundle IDs in a plist (for the untouched-kext check). */
/* Bundle IDs of the top-level _PrelinkInfoDictionary entries only.
 * Nested references (inside IOKitPersonalities / OSBundleLibraries) name
 * kexts that are not entries themselves and must not be counted. */
static char (*collect_ids(const char *plist, int *out_count))[256] {
    char (*list)[256] = malloc(512 * sizeof(*list));
    int n = 0;
    const char *needle = "<key>CFBundleIdentifier</key><string>";
    size_t nlen = strlen(needle);
    for (const char *p = plist; (p = strstr(p, needle)); p += nlen) {
        const char *s = p + nlen, *e = strstr(s, "</string>");
        if (!e || e - s >= 255) continue;
        if (n == 512) break;
        /* Depth of the enclosing dict: 2 == top-level entry. */
        int depth = 0;
        for (const char *q = plist; q < p; q++) {
            if (!strncmp(q, "<dict>", 6)) depth++;
            else if (!strncmp(q, "</dict>", 7)) { if (depth > 0) depth--; }
        }
        if (depth != 2) continue;
        char tmp[256];
        snprintf(tmp, sizeof(tmp), "%.*s", (int)(e - s), s);
        bool dup = false;
        for (int k = 0; k < n; k++) if (!strcmp(list[k], tmp)) dup = true;
        if (dup) continue;
        snprintf(list[n], 256, "%s", tmp);
        n++;
    }
    *out_count = n;
    return list;
}

/* Simple open-addressing hash set for uint32 (KASLR dedup). */
struct u32set {
    uint32_t *keys;
    uint8_t *used;
    size_t cap, count;
};
static uint32_t hash_u32(uint32_t x) {
    x ^= x >> 16; x *= 0x7feb352dU; x ^= x >> 15; x *= 0x846ca68bU; x ^= x >> 16;
    return x;
}
static void u32set_init(struct u32set *set, size_t want) {
    size_t cap = 16;
    while (cap < want * 2) cap <<= 1;
    set->cap = cap; set->count = 0;
    set->keys = calloc(cap, sizeof(uint32_t));
    set->used = calloc(cap, 1);
}
static bool u32set_add(struct u32set *set, uint32_t v) {
    size_t i = hash_u32(v) & (set->cap - 1);
    while (set->used[i]) {
        if (set->keys[i] == v) return false;
        i = (i + 1) & (set->cap - 1);
    }
    set->used[i] = 1; set->keys[i] = v; set->count++;
    return true;
}

/* Bounded string copy (snprintf would warn under -Werror=format-truncation). */
static void copy_capped(char *dst, size_t dstsz, const char *src) {
    size_t n = strlen(src);
    if (n >= dstsz) n = dstsz - 1;
    memcpy(dst, src, n);
    dst[n] = 0;
}

/* Address -> owning kext map for the source kernel. Used to discover which
 * kexts the targets actually reference (declared OSBundleLibraries deps are
 * not the whole story: e.g. AppleEmbeddedAudio / IOAccessoryManager are
 * referenced by data pointers but declared by no target). */
struct addr_owner { char bundle_id[256]; struct kext_info ki; };
static int build_addr_map(struct kernel *src, const char *src_plist,
                          struct addr_owner **out) {
    int nids = 0;
    char (*ids)[256] = collect_ids(src_plist, &nids);
    struct addr_owner *map = calloc((size_t)nids, sizeof(*map));
    int n = 0;
    for (int i = 0; i < nids; i++) {
        /* KPI pseudo-kexts are the kernel itself: their LoadAddr points at a
         * stale on-disk header whose __LINKEDIT has no backing in the image;
         * parse_kext_segs must never be called on them. */
        if (!strncmp(ids[i], "com.apple.kpi.", 14)) continue;
        uint64_t la = 0, sz = 0, sa = 0, km = 0;
        if (getenv("KCTOOL_DEBUG_MAP")) fprintf(stderr, "map: %s\n", ids[i]);
        if (!find_kext_in_plist(src_plist, ids[i], &la, &sz, &sa, &km)) { if (getenv("KCTOOL_DEBUG_MAP")) fprintf(stderr, "map: %s no-addr\n", ids[i]); continue; }
        if (getenv("KCTOOL_DEBUG_MAP")) fprintf(stderr, "map: %s la=%llx\n", ids[i], (unsigned long long)la);
        copy_capped(map[n].bundle_id, sizeof(map[n].bundle_id), ids[i]);
        parse_kext_segs(src, la, &map[n].ki);
        if (getenv("KCTOOL_DEBUG_MAP")) fprintf(stderr, "map: %s nseg=%d\n", ids[i], map[n].ki.nseg);
        if (map[n].ki.nseg == 0) continue;
        n++;
    }
    free(ids);
    *out = map;
    return n;
}
static const char *owner_bundle(struct addr_owner *map, int n, uint64_t va) {
    for (int i = 0; i < n; i++)
        for (int j = 0; j < map[i].ki.nseg; j++) {
            struct seg_info *sg = &map[i].ki.segs[j];
            if (va >= sg->vmaddr && va - sg->vmaddr < sg->filesize)
                return map[i].bundle_id;
        }
    return NULL;
}
static bool va_in_target(struct target *t, uint64_t va) {
    for (int j = 0; j < t->ki.nseg; j++) {
        struct seg_info *sg = &t->ki.segs[j];
        if (va >= sg->vmaddr && va - sg->vmaddr < sg->filesize) return true;
    }
    return false;
}

/* ---- main ---- */

/* Phase 2: retry every deferred fixup with the complete bindings cache.
 * resolve_private now also tries match_vtable (g_vtable_enabled), whose
 * anchors are the sparse bindings established in phase 1. A retry that
 * succeeds caches a binding, so later retries see it as an anchor.
 * Returns the number still unresolved. */
static unsigned retry_deferred(uint8_t *out, struct kernel *src, struct kernel *dst) {
    g_vtable_enabled = true;
    g_defer_unresolved = false;
    unsigned fixed = 0;
    unsigned kind_count[4] = {0,0,0,0}, kind_fixed[4] = {0,0,0,0};
    for (unsigned i = 0; i < g_ndeferred; i++) kind_count[g_deferred[i].kind]++;
    /* Fixed-point loop: a retry that succeeds caches a binding, which may
     * serve as an anchor for an earlier deferred item (cascading now works
     * because vt_build_anchors rebuilds when nbindings grows), so repeat
     * passes until a full pass resolves nothing new. */
    for (;;) {
        unsigned pass_fixed = 0;
        for (unsigned i = 0; i < g_ndeferred; i++) {
            struct deferred_fix *d = &g_deferred[i];
            if (d->resolved) continue;
            uint64_t mapped = resolve_private(src, dst, d->src_value, 0);
            if (!mapped) continue;
            if (d->kind == 0) {
                memcpy(out + d->out_fo, &mapped, 8);
            } else if (d->kind == 1) {
                /* ADRP pair: re-encode both words from the verbatim originals
                 * phase 1 wrote. */
                uint32_t w = read32(out + d->out_fo);
                uint32_t next = read32(out + d->aux_fo);
                int64_t pages = ((int64_t)(mapped & ~4095ULL) - (int64_t)(d->npc & ~4095ULL)) / 4096;
                if (pages < -(1 << 20) || pages >= (1 << 20) ||
                    (d->aux_scale && (mapped & ((1ULL << d->aux_scale) - 1)))) {
                    fprintf(stderr, "Phase 2: unencodable ADRP target %llx in %s\n",
                            (unsigned long long)d->src_value, d->kext);
                    continue;
                }
                uint32_t imm21 = (uint32_t)pages & 0x1fffff;
                uint32_t patched = (w & ~0x60ffffe0U) | ((imm21 & 3) << 29) | ((imm21 >> 2) << 5);
                write32(out + d->out_fo, patched);
                uint32_t new_next = (next & ~(4095U << 10)) |
                    (((mapped & 4095) >> (d->aux_is_add ? 0 : d->aux_scale)) << 10);
                write32(out + d->aux_fo, new_next);
            } else if (d->kind == 2) {
                uint32_t w = read32(out + d->out_fo);
                int64_t delta = (int64_t)mapped - (int64_t)d->npc;
                if (delta < -(1<<20) || delta >= (1<<20)) {
                    fprintf(stderr, "Phase 2: ADR out of range %llx in %s\n",
                            (unsigned long long)d->src_value, d->kext);
                    continue;
                }
                uint32_t im = (uint32_t)delta & 0x1fffff;
                write32(out + d->out_fo, (w & ~0x60ffffe0U) | ((im & 3) << 29) | ((im >> 2) << 5));
            } else {
                /* kind 3 (branch): range-check BEFORE encode_delta, which
                 * hard-exits on out-of-range input; an unencodable branch
                 * stays unresolved like kinds 1/2 instead of aborting the
                 * whole run (before 2026-12-29 it called exit(1) even in
                 * diagnostic mode). Range condition mirrors encode_delta. */
                uint32_t w = read32(out + d->out_fo);
                int64_t delta = (int64_t)mapped - (int64_t)d->npc;
                int64_t unit = 1LL << 2;
                if (delta % unit || delta / unit < -(1LL << (d->aux_bits - 1)) ||
                    delta / unit >= (1LL << (d->aux_bits - 1))) {
                    fprintf(stderr, "Phase 2: branch out of range %llx in %s\n",
                            (unsigned long long)d->src_value, d->kext);
                    continue;
                }
                write32(out + d->out_fo, encode_delta(w, delta, d->aux_bits, 2, d->aux_field));
            }
            fixed++;
            d->resolved = true;
            kind_fixed[d->kind]++;
            pass_fixed++;
        }
        if (!pass_fixed) break;
    }
    unsigned left = g_ndeferred - fixed;
    if (getenv("KCTOOL_DEBUG_VT"))
        fprintf(stderr, "Phase 2 kinds: slots %u/%u, ADRP %u/%u, ADR %u/%u, branch %u/%u\n",
                kind_fixed[0], kind_count[0], kind_fixed[1], kind_count[1],
                kind_fixed[2], kind_count[2], kind_fixed[3], kind_count[3]);
    printf("Phase 2: %u deferred fixups retried, %u resolved, %u still unresolved\n",
           g_ndeferred, fixed, left);
    return left;
}

int main(int argc, char **argv) {
    if (argc != 5) {
        fprintf(stderr, "Usage: %s <dst_kernel> <src_kernel> <output> <targets-file>\n", argv[0]);
        return 1;
    }

    struct stat input_stat, output_stat;
    for (int i = 1; i <= 2; i++) {
        if (!stat(argv[i], &input_stat) && !stat(argv[3], &output_stat) &&
            input_stat.st_dev == output_stat.st_dev && input_stat.st_ino == output_stat.st_ino) {
            fprintf(stderr, "Output must not alias an input file\n"); return 1;
        }
    }
    FILE *f;
    struct kernel dst, src;
    memset(&dst, 0, sizeof(dst));
    memset(&src, 0, sizeof(src));

    f = fopen(argv[1], "rb");
    if (!f) { perror(argv[1]); return 1; }
    fseek(f, 0, SEEK_END); dst.len = ftell(f); fseek(f, 0, SEEK_SET);
    dst.data = malloc(dst.len);
    if (dst.len < 32 || fread(dst.data, 1, dst.len, f) != dst.len) { fprintf(stderr, "Invalid destination read\n"); return 1; }
    fclose(f);

    f = fopen(argv[2], "rb");
    if (!f) { perror(argv[2]); return 1; }
    fseek(f, 0, SEEK_END); src.len = ftell(f); fseek(f, 0, SEEK_SET);
    src.data = malloc(src.len);
    if (src.len < 32 || fread(src.data, 1, src.len, f) != src.len) { fprintf(stderr, "Invalid source read\n"); return 1; }
    fclose(f);

    /* Both sides may be FAT; normalize to the single plain arm64 slice. */
    select_source_slice(&dst);
    select_source_slice(&src);
    parse_kernel(&dst);
    parse_kernel(&src);

    printf("Dst kernel: %zu bytes, %d segments\n", dst.len, dst.nseg);
    printf("Src kernel: %zu bytes, %d segments\n", src.len, src.nseg);

    int ntargets = 0;
    char (*tids)[256] = read_targets(argv[4], &ntargets);
    if (!ntargets) { fprintf(stderr, "No targets in %s\n", argv[4]); return 1; }
    printf("Targets: %d\n", ntargets);

    uint64_t dst_pi_off, dst_pi_max;
    char *dst_plist = find_prelink_info(&dst, &dst_pi_off, &dst_pi_max);
    if (!dst_plist) { fprintf(stderr, "No __PRELINK_INFO in destination\n"); return 1; }
    uint64_t src_pi_off, src_pi_max;
    char *src_plist = find_prelink_info(&src, &src_pi_off, &src_pi_max);
    if (!src_plist) { fprintf(stderr, "No __PRELINK_INFO in source\n"); return 1; }

    struct target targets[MAX_KEXTS];
    memset(targets, 0, sizeof(targets));

    /* ---- Validate targets, extract donor dicts, check dependencies ---- */
    for (int i = 0; i < ntargets; i++) {
        struct target *t = &targets[i];
        snprintf(t->bundle_id, sizeof(t->bundle_id), "%s", tids[i]);
        const char *shortp = strrchr(t->bundle_id, '.');
        copy_capped(t->short_name, sizeof(t->short_name), shortp ? shortp + 1 : t->bundle_id);

        char needle[512];
        {
            const char *pre = "<key>CFBundleIdentifier</key><string>";
            const char *post = "</string>";
            size_t idlen = strlen(t->bundle_id);
            memcpy(needle, pre, strlen(pre));
            memcpy(needle + strlen(pre), t->bundle_id, idlen);
            memcpy(needle + strlen(pre) + idlen, post, strlen(post) + 1);
        }
        if (strstr(dst_plist, needle)) {
            fprintf(stderr, "Destination already contains %s\n", t->bundle_id); return 1;
        }
        struct kext_info *ki = &t->ki;
        memset(ki, 0, sizeof(*ki));
        copy_capped(ki->bundle_id, sizeof(ki->bundle_id), t->bundle_id);
        if (find_kext_in_donor_plist(src_plist, t->bundle_id, &ki->load_addr, &ki->size,
                               &ki->source_addr, &ki->kmod_info_addr)) {
            t->codeless = false;
            parse_kext_segs(&src, ki->load_addr, ki);
            if (ki->nseg != 5) { fprintf(stderr, "Unsupported donor segment layout for %s (%d segs)\n", t->bundle_id, ki->nseg); return 1; }
            int nscratch = 0;
            for (int j = 0; j < ki->nseg; j++) {
                struct seg_info *sg = &ki->segs[j];
                if (!strcmp(sg->name, "__LINKEDIT")) {
                    if (sg->vmsize || sg->filesize) { fprintf(stderr, "Nonempty donor LINKEDIT for %s\n", t->bundle_id); return 1; }
                } else if (!strcmp(sg->name, "scratch")) {
                    nscratch++;
                } else if (strcmp(sg->name, "__TEXT") && strcmp(sg->name, "__TEXT_EXEC") &&
                           strcmp(sg->name, "__DATA") && strcmp(sg->name, "__DATA_CONST")) {
                    fprintf(stderr, "Unsupported donor segment %s for %s\n", sg->name, t->bundle_id); return 1;
                }
            }
            if (nscratch > 1) { fprintf(stderr, "Multiple scratch segments for %s\n", t->bundle_id); return 1; }
            printf("\n%s: load=%llx size=%llx kmod=%llx segs=%d scratch=%d\n",
                   t->short_name, (unsigned long long)ki->load_addr,
                   (unsigned long long)ki->size, (unsigned long long)ki->kmod_info_addr,
                   ki->nseg, nscratch);
            for (int j = 0; j < ki->nseg; j++)
                printf("  %-16s vm=%llx vmsize=%llx filesize=%llx\n", ki->segs[j].name,
                       (unsigned long long)ki->segs[j].vmaddr,
                       (unsigned long long)ki->segs[j].vmsize,
                       (unsigned long long)ki->segs[j].filesize);
        } else {
            char *raw = extract_kext_dict(src_plist, t->bundle_id);
            if (!raw) { fprintf(stderr, "Cannot find %s in source kernel\n", t->bundle_id); return 1; }
            t->expanded = expand_xml(raw, src_plist, 0);
            free(raw);
            if (strstr(t->expanded, "_PrelinkExecutableLoadAddr")) {
                fprintf(stderr, "%s has a load address but find_kext_in_plist failed\n", t->bundle_id); return 1;
            }
            t->codeless = true;
            printf("\n%s: codeless (dict-only injection)\n", t->short_name);
        }
        if (!t->codeless) {
            char *raw = extract_kext_dict(src_plist, t->bundle_id);
            if (!raw) { fprintf(stderr, "Cannot extract donor metadata for %s\n", t->bundle_id); return 1; }
            t->expanded = expand_xml(raw, src_plist, 0);
            free(raw);
        }
        /* OSBundleLibraries must be in the receiver or in the target list. */
        const char *libs = strstr(t->expanded, "<key>OSBundleLibraries</key>");
        if (libs) {
            libs = strstr(libs, "<dict>");
            if (!libs) { fprintf(stderr, "Bad OSBundleLibraries in %s\n", t->bundle_id); return 1; }
            const char *libs_end = xml_end(libs);
            for (const char *q = libs; (q = strstr(q, "<key>")) && q < libs_end; q += 5) {
                const char *end = strstr(q, "</key>");
                char id[256];
                if (!end || end - q - 5 >= 255) { fprintf(stderr, "Bad dependency id in %s\n", t->bundle_id); return 1; }
                snprintf(id, sizeof(id), "%.*s", (int)(end - q - 5), q + 5);
                bool in_dst = extract_kext_dict(dst_plist, id) != NULL;
                bool in_targets = false;
                for (int k = 0; k < ntargets; k++) if (!strcmp(tids[k], id)) in_targets = true;
                if (!in_dst && !in_targets) {
                    fprintf(stderr, "Missing receiver dependency %s (needed by %s)\n", id, t->bundle_id);
                    return 1;
                }
            }
        }
    }

    /* ---- KASLR tables (parsed before dep discovery: slot values identify
     * which kexts the targets actually reference) ---- */
    struct kaslr_table src_kt, dst_kt;
    if (!parse_kaslr_table(&src, &src_kt)) { fprintf(stderr, "Failed to parse source KASLR table\n"); return 1; }
    if (!parse_kaslr_table(&dst, &dst_kt)) { fprintf(stderr, "Failed to parse dst KASLR table\n"); return 1; }
    printf("KASLR offsets: src=%u dst=%u\n", src_kt.count, dst_kt.count);

    /* ---- Dependency code images (union of OSBundleLibraries, minus KPI) ---- */
    char dep_names[MAX_DEPS][256];
    unsigned ndeps = 0;
    for (int i = 0; i < ntargets; i++) {
        const char *libs = strstr(targets[i].expanded, "<key>OSBundleLibraries</key>");
        if (!libs) continue;
        libs = strstr(libs, "<dict>");
        if (!libs) continue;
        const char *libs_end = xml_end(libs);
        for (const char *q = libs; (q = strstr(q, "<key>")) && q < libs_end; q += 5) {
            const char *end = strstr(q, "</key>");
            if (!end || end - q - 5 >= 255) continue;
            char id[256];
            snprintf(id, sizeof(id), "%.*s", (int)(end - q - 5), q + 5);
            if (!strncmp(id, "com.apple.kpi.", 14)) continue;
            bool dup = false;
            for (int k = 0; k < ntargets; k++) if (!strcmp(tids[k], id)) dup = true;
            for (unsigned k = 0; k < ndeps; k++) if (!strcmp(dep_names[k], id)) dup = true;
            if (dup) continue;
            if (ndeps == MAX_DEPS) { fprintf(stderr, "Too many dependencies\n"); return 1; }
            snprintf(dep_names[ndeps], 256, "%s", id);
            ndeps++;
        }
    }
    /* ---- Discover kexts actually referenced by the targets' KASLR slots.
     * Declared deps miss e.g. AppleEmbeddedAudio / IOAccessoryManager, which
     * the targets reference through data pointers only. (Measured: cross-kext
     * references in the 13 targets are all KASLR data pointers, zero
     * instruction references, so scanning slots covers the referenced set.) */
    {
        struct addr_owner *amap = NULL;
        int namap = build_addr_map(&src, src_plist, &amap);
        unsigned cross_target = 0;
        for (uint32_t si = 0; si < src_kt.count; si++) {
            uint32_t off = src_kt.offsets[si];
            if (off + 8 > src.len) continue;
            int64_t slot_va = fileoff_to_va(&src, off);
            if (slot_va < 0) continue;
            int ti = -1;
            for (int i = 0; i < ntargets; i++)
                if (va_in_target(&targets[i], (uint64_t)slot_va)) { ti = i; break; }
            if (ti < 0) continue;
            uint64_t val = u64(src.data + off);
            if (va_in_target(&targets[ti], val)) continue; /* self pointer */
            const char *owner = owner_bundle(amap, namap, val);
            if (!owner) continue;
            bool is_target = false;
            for (int k = 0; k < ntargets; k++) if (!strcmp(tids[k], owner)) is_target = true;
            if (is_target) { cross_target++; continue; }
            if (!strncmp(owner, "com.apple.kpi.", 14)) continue;
            bool dup = false;
            for (unsigned k = 0; k < ndeps; k++) if (!strcmp(dep_names[k], owner)) dup = true;
            if (dup) continue;
            if (ndeps == MAX_DEPS) { fprintf(stderr, "Too many dependencies\n"); return 1; }
            snprintf(dep_names[ndeps], 256, "%s", owner);
            ndeps++;
        }
        printf("Referenced-kext discovery: %u dep entries total, %u slots point into another target\n",
               ndeps, cross_target);
        free(amap);
    }
    printf("\nCross-kext dependency table: %u entries\n", ndeps);
    build_dep_images(&src, &dst, dep_names, ndeps);

    /* ---- Placement in the new `extra 0` segment (W1 layout) ---- */
    int pii = seg_by_name(&dst, "__PRELINK_INFO");
    struct seg_info *pis = &dst.segs[pii];
    if (pis->fileoff + pis->filesize != dst.len) {
        fprintf(stderr, "__PRELINK_INFO is not the last segment in the file; unsupported layout\n");
        return 1;
    }
    uint64_t extra_vm = pis->vmaddr, extra_fo = pis->fileoff;
    uint64_t cur_vm = extra_vm, cur_fo = extra_fo;
    int ncode = 0;
    for (int i = 0; i < ntargets; i++) {
        struct target *t = &targets[i];
        if (t->codeless) continue;
        ncode++;
        struct placement *pl = &t->pl;
        memset(pl, 0, sizeof(*pl));
        for (int j = 0; j < t->ki.nseg; j++) {
            struct seg_info *sg = &t->ki.segs[j];
            if (!strcmp(sg->name, "__LINKEDIT")) continue;
            /* __DATA reserves vmsize (BSS); everything else reserves filesize. */
            uint64_t sz = !strcmp(sg->name, "__DATA") ? sg->vmsize : sg->filesize;
            cur_vm = align_up_u64(cur_vm, 64);
            cur_fo = align_up_u64(cur_fo, 64);
            if (!strcmp(sg->name, "__TEXT")) { pl->text_vm = cur_vm; pl->text_fo = cur_fo; }
            else if (!strcmp(sg->name, "__TEXT_EXEC")) { pl->texec_vm = cur_vm; pl->texec_fo = cur_fo; }
            else if (!strcmp(sg->name, "__DATA")) { pl->data_vm = cur_vm; pl->data_fo = cur_fo; }
            else if (!strcmp(sg->name, "__DATA_CONST")) { pl->dconst_vm = cur_vm; pl->dconst_fo = cur_fo; }
            else if (!strcmp(sg->name, "scratch")) { pl->scratch_vm = cur_vm; pl->scratch_fo = cur_fo; pl->has_scratch = true; }
            cur_vm += sz;
            cur_fo += sz;
        }
    }
    uint64_t extra0_size = align_up_u64(cur_vm - extra_vm, 0x1000);
    const uint64_t scratch_seg_size = 0x4000;
    uint64_t new_pi_vm = pis->vmaddr + extra0_size + scratch_seg_size;
    uint64_t new_pi_fo = pis->fileoff + extra0_size + scratch_seg_size;
    printf("\nextra 0: vm=%llx fo=%llx size=%llx (%llu bytes)\n",
           (unsigned long long)extra_vm, (unsigned long long)extra_fo,
           (unsigned long long)extra0_size, (unsigned long long)extra0_size);
    printf("__PRELINK_INFO moves to vm=%llx fo=%llx\n",
           (unsigned long long)new_pi_vm, (unsigned long long)new_pi_fo);

    /* ---- Build final plist entries (addresses now known) ---- */
    size_t total_insert = 0;
    for (int i = 0; i < ntargets; i++) {
        struct target *t = &targets[i];
        char *entry = t->expanded;
        t->expanded = NULL;
        if (!t->codeless) {
            entry = set_xml_address(entry, "_PrelinkExecutableLoadAddr", t->pl.text_vm);
            if (strstr(entry, "_PrelinkExecutableSourceAddr"))
                entry = set_xml_address(entry, "_PrelinkExecutableSourceAddr", t->pl.text_vm);
            uint64_t kmod = 0;
            for (int j = 0; j < t->ki.nseg; j++)
                if (!strcmp(t->ki.segs[j].name, "__DATA"))
                    kmod = t->pl.data_vm + t->ki.kmod_info_addr - t->ki.segs[j].vmaddr;
            entry = set_xml_address(entry, "_PrelinkKmodInfo", kmod);
        }
        t->entry = entry;
        total_insert += strlen(entry);
        printf("  entry %s: %zu bytes%s\n", t->short_name, strlen(entry), t->codeless ? " (codeless)" : "");
    }

    /* ---- __PRELINK_INFO expansion: entries + KASLR growth + slack ---- */
    uint32_t new_slots_max = 0;
    for (uint32_t r = 0; r < src_kt.count; r++) {
        uint64_t loc = src_kt.prelink_text_base + src_kt.offsets[r];
        for (int i = 0; i < ntargets; i++) {
            if (targets[i].codeless) continue;
            for (int j = 0; j < targets[i].ki.nseg; j++) {
                struct seg_info *sg = &targets[i].ki.segs[j];
                if (loc >= sg->vmaddr && loc - sg->vmaddr + 8 <= sg->filesize) { new_slots_max++; goto next_slot; }
            }
        }
    next_slot:;
    }
    size_t new_b64_max = 4 * ((4ULL + 4ULL * (dst_kt.count + new_slots_max) + 2) / 3);
    size_t kaslr_growth = new_b64_max > dst_kt.base64_len ? new_b64_max - dst_kt.base64_len : 0;
    uint64_t expand = align_up_u64(total_insert + kaslr_growth + 0x2000, 0x1000);
    printf("Entries %zu bytes, KASLR growth <= %zu bytes, new __PRELINK_INFO slots <= %u\n",
           total_insert, kaslr_growth, new_slots_max);
    printf("__PRELINK_INFO expansion: %llx (filesize %llx -> %llx)\n",
           (unsigned long long)expand, (unsigned long long)pis->filesize,
           (unsigned long long)(pis->filesize + expand));

    /* ---- Build the output buffer with the new layout ---- */
    uint64_t new_pi_fs = pis->filesize + expand;
    size_t new_len = dst.len + extra0_size + scratch_seg_size + expand;
    uint8_t *out = calloc(1, new_len);
    memcpy(out, dst.data, pis->fileoff);
    memcpy(out + new_pi_fo, dst.data + pis->fileoff, pis->filesize);
    /* extra 0 + kernel scratch regions stay zero; kernel scratch stub is
     * deliberately not reproduced (per-build immediates, unknown semantics). */
    struct mach_header_64 *omh = (struct mach_header_64 *)out;
    uint32_t old_sizeofcmds = omh->sizeofcmds;
    /* Append the two new segment commands after the existing ones. The
     * header has zero slack after the load commands (verified: zeros until
     * the first __TEXT section at fileoff 0x44e0), so 144 bytes fit. */
    uint32_t nc_off = 32 + old_sizeofcmds;
    if (nc_off + 144 > pis->fileoff) { fprintf(stderr, "No room for new load commands\n"); return 1; }
    struct segment_command_64 *nc = (struct segment_command_64 *)(out + nc_off);
    memset(nc, 0, 144);
    nc[0].cmd = LC_SEGMENT_64; nc[0].cmdsize = 72;
    memcpy(nc[0].segname, "extra 0", 7);
    nc[0].vmaddr = extra_vm; nc[0].vmsize = extra0_size;
    nc[0].fileoff = extra_fo; nc[0].filesize = extra0_size;
    nc[0].maxprot = 7; nc[0].initprot = 7; nc[0].nsects = 0; nc[0].flags = 0;
    nc[1].cmd = LC_SEGMENT_64; nc[1].cmdsize = 72;
    memcpy(nc[1].segname, "scratch", 7);
    nc[1].vmaddr = extra_vm + extra0_size; nc[1].vmsize = scratch_seg_size;
    nc[1].fileoff = extra_fo + extra0_size; nc[1].filesize = scratch_seg_size;
    nc[1].maxprot = 5; nc[1].initprot = 5; nc[1].nsects = 0; nc[1].flags = 0;
    omh->ncmds += 2;
    omh->sizeofcmds += 144;
    /* Update the __PRELINK_INFO command in place. */
    {
        uint32_t off = 32;
        for (uint32_t ci = 0; ci < omh->ncmds; ci++) {
            struct load_command *lc = (struct load_command *)(out + off);
            if (lc->cmd == LC_SEGMENT_64) {
                struct segment_command_64 *sc = (struct segment_command_64 *)lc;
                if (!strncmp(sc->segname, "__PRELINK_INFO", 16)) {
                    sc->vmaddr = new_pi_vm;
                    sc->fileoff = new_pi_fo;
                    sc->filesize = new_pi_fs;
                    sc->vmsize = pis->vmsize + expand;
                    /* The __info section covers the whole segment (addr ==
                     * seg vmaddr, offset == seg fileoff, size == seg
                     * filesize, as in stock and in the prebuilt
                     * kernelcache). It must move with the segment: XNU and
                     * ipsw read the prelink plist through this section, and
                     * the old offset now points at `extra 0` (injected kext
                     * code). Without this, `ipsw kernel kexts` fails with
                     * "failed to decode __PRELINK_INFO.__info section".
                     * __PLK_LLVM_COV / __PLK_LINKEDIT (size 0, old address)
                     * are left alone, matching the prebuilt kernelcache. */
                    struct section_64 *sec = (struct section_64 *)(sc + 1);
                    for (uint32_t si = 0; si < sc->nsects; si++) {
                        if (!strncmp(sec[si].sectname, "__info", 16) &&
                            !strncmp(sec[si].segname, "__PRELINK_INFO", 16)) {
                            sec[si].addr = new_pi_vm;
                            sec[si].size = new_pi_fs;
                            sec[si].offset = (uint32_t)new_pi_fo;
                            printf("__PRELINK_INFO.__info section -> addr=%llx size=%llx offset=%llx\n",
                                   (unsigned long long)new_pi_vm,
                                   (unsigned long long)new_pi_fs,
                                   (unsigned long long)new_pi_fo);
                        }
                    }
                    break;
                }
            }
            off += lc->cmdsize;
        }
    }
    struct kernel outk;
    memset(&outk, 0, sizeof(outk));
    outk.data = out;
    outk.len = new_len;
    parse_kernel(&outk);
    printf("Output layout: %zu bytes, %d segments, ncmds=%u sizeofcmds=%u\n",
           new_len, outk.nseg, omh->ncmds, omh->sizeofcmds);

    /* ---- Graft loop ---- */
    uint32_t *all_new_kaslr = malloc(((uint64_t)ncode * src_kt.count + 1) * sizeof(uint32_t));
    int total_new_kaslr = 0;
    g_skip_consumer = 0;
    /* Phase 1: unresolved cross-version pointers are deferred, not aborted
     * on; match_vtable stays disabled until the bindings cache is complete
     * (its anchors must be the sparse bindings of phase 1, see vt_anchor). */
    g_defer_unresolved = true;
    for (int i = 0; i < ntargets; i++) {
        struct target *t = &targets[i];
        if (t->codeless) continue;
        struct kext_info *ki = &t->ki;
        struct placement *pl = &t->pl;
        printf("\n--- Placing %s ---\n", t->short_name);
        printf("  __TEXT       = %llx (fo %llx)\n", (unsigned long long)pl->text_vm, (unsigned long long)pl->text_fo);
        printf("  __TEXT_EXEC  = %llx (fo %llx)\n", (unsigned long long)pl->texec_vm, (unsigned long long)pl->texec_fo);
        printf("  __DATA       = %llx (fo %llx)\n", (unsigned long long)pl->data_vm, (unsigned long long)pl->data_fo);
        printf("  __DATA_CONST = %llx (fo %llx)\n", (unsigned long long)pl->dconst_vm, (unsigned long long)pl->dconst_fo);
        if (pl->has_scratch) printf("  scratch      = %llx (fo %llx)\n", (unsigned long long)pl->scratch_vm, (unsigned long long)pl->scratch_fo);
        for (int j = 0; j < ki->nseg; j++) {
            struct seg_info *sg = &ki->segs[j];
            int64_t src_fo = vm_to_fileoff(&src, sg->vmaddr);
            if (!strcmp(sg->name, "__TEXT")) {
                if (src_fo >= 0 && sg->filesize > 0)
                    memcpy(out + pl->text_fo, src.data + src_fo, sg->filesize);
            } else if (!strcmp(sg->name, "__TEXT_EXEC")) {
                copy_and_fixup_segment(out, &src, sg, pl->texec_fo, pl->texec_vm);
            } else if (!strcmp(sg->name, "__DATA")) {
                if (src_fo >= 0 && sg->filesize > 0)
                    memcpy(out + pl->data_fo, src.data + src_fo, sg->filesize);
            } else if (!strcmp(sg->name, "__DATA_CONST")) {
                copy_and_fixup_segment(out, &src, sg, pl->dconst_fo, pl->dconst_vm);
            } else if (!strcmp(sg->name, "scratch")) {
                if (src_fo >= 0 && sg->filesize > 0)
                    memcpy(out + pl->scratch_fo, src.data + src_fo, sg->filesize);
            }
        }
        fixup_instructions(out, &src, &dst, ki, pl);
        rewrite_kext_header(out, pl->text_fo, ki, pl, true);
        uint32_t *new_offsets;
        int new_count;
        int fixed = fixup_pointers(out, &src, &dst, ki, pl,
                                   &src_kt, &dst_kt, 0,
                                   &new_offsets, &new_count);
        printf("  Fixed %d KASLR-tracked pointers\n", fixed);
        for (int j = 0; j < new_count; j++)
            all_new_kaslr[total_new_kaslr++] = new_offsets[j];
        free(new_offsets);
        int64_t kmod_fo = -1;
        for (int j = 0; j < ki->nseg; j++) {
            if (strcmp(ki->segs[j].name, "__DATA") == 0) {
                if (ki->kmod_info_addr < ki->segs[j].vmaddr ||
                    ki->kmod_info_addr - ki->segs[j].vmaddr > ki->segs[j].filesize ||
                    ki->segs[j].filesize - (ki->kmod_info_addr - ki->segs[j].vmaddr) < 196) {
                    fprintf(stderr, "Invalid donor kmod_info\n"); return 1;
                }
                kmod_fo = (int64_t)(pl->data_fo + (ki->kmod_info_addr - ki->segs[j].vmaddr));
                break;
            }
        }
        if (kmod_fo >= 0) {
            uint64_t text_size = 0;
            for (int j = 0; j < ki->nseg; j++)
                if (!strcmp(ki->segs[j].name, "__TEXT")) text_size = ki->segs[j].filesize;
            fixup_kmod_info(out, kmod_fo, pl, ki->segs[0].vmaddr, 0, text_size);
            uint64_t start_ptr, stop_ptr;
            memcpy(&start_ptr, out + kmod_fo + KMOD_START_OFF, 8);
            memcpy(&stop_ptr, out + kmod_fo + KMOD_STOP_OFF, 8);
            printf("  kmod_info at fo=%llx, addr=%llx start=%llx stop=%llx\n",
                   (unsigned long long)kmod_fo, (unsigned long long)pl->text_vm,
                   (unsigned long long)start_ptr, (unsigned long long)stop_ptr);
        }
    }

    /* ---- Phase 2: retry deferred fixups with the complete cache ---- */
    unsigned left = retry_deferred(out, &src, &dst);
    if (left) {
        if (getenv("KCTOOL_ALLOW_UNRESOLVED")) {
            /* Diagnostic mode: report what stayed unresolved, as before,
             * and keep the (invalid) output for counting. */
            for (unsigned i = 0; i < g_ndeferred; i++) {
                struct deferred_fix *d = &g_deferred[i];
                if (!d->resolved)
                    /* Only kind 0 (pointer slots) substitutes 0; deferred
                     * instructions (kinds 1/2/3) keep their original words. */
                    fprintf(stderr, "UNRESOLVED %llx in %s (%s; output invalid)\n",
                            (unsigned long long)d->src_value, d->kext,
                            d->kind == 0 ? "substituting 0" : "original instruction kept");
            }
        } else {
            fprintf(stderr, "Phase 2 left %u fixups unresolved; refusing output\n", left);
            return 1;
        }
    }

    /* ---- Update KASLR offset table (hash dedup) ---- */
    printf("\nUpdating KASLR table: adding %d new offsets to %u existing\n",
           total_new_kaslr, dst_kt.count);
    struct u32set seen;
    u32set_init(&seen, dst_kt.count + total_new_kaslr);
    uint32_t new_total = dst_kt.count;
    uint32_t *merged = malloc((dst_kt.count + (uint32_t)total_new_kaslr) * 4);
    memcpy(merged, dst_kt.offsets, dst_kt.count * 4);
    for (uint32_t j = 0; j < dst_kt.count; j++) u32set_add(&seen, merged[j]);
    for (int j = 0; j < total_new_kaslr; j++)
        if (u32set_add(&seen, all_new_kaslr[j])) merged[new_total++] = all_new_kaslr[j];
    size_t new_table_size = 4 + new_total * 4;
    uint8_t *new_table = malloc(new_table_size);
    memcpy(new_table, &new_total, 4);
    memcpy(new_table + 4, merged, new_total * 4);
    size_t new_b64_len;
    char *new_b64 = b64_encode(new_table, new_table_size, &new_b64_len);
    uint64_t out_pi_off, out_pi_max;
    find_prelink_info(&outk, &out_pi_off, &out_pi_max);
    char *kaslr_key = strstr((char *)(out + out_pi_off), "_PrelinkLinkKASLROffsets");
    if (!kaslr_key) { fprintf(stderr, "Cannot find KASLR key in output plist\n"); return 1; }
    char *data_tag = strstr(kaslr_key, "<data");
    char *data_content = strchr(data_tag, '>') + 1;
    char *data_end = strstr(data_content, "</data>");
    size_t old_b64_len = data_end - data_content;
    if (new_b64_len <= old_b64_len) {
        memcpy(data_content, new_b64, new_b64_len);
        memset(data_content + new_b64_len, ' ', old_b64_len - new_b64_len);
    } else {
        size_t expand2 = new_b64_len - old_b64_len;
        size_t pi_end_off = out_pi_off + out_pi_max;
        size_t data_end_abs = (data_end - (char *)out);
        size_t tail_len = pi_end_off - data_end_abs;
        size_t null_at_end = 0;
        for (size_t q = pi_end_off - 1; q > out_pi_off; q--) {
            if (out[q] != 0) break;
            null_at_end++;
        }
        if (expand2 > null_at_end) {
            fprintf(stderr, "Not enough space in __PRELINK_INFO for expanded KASLR table\n");
            return 1;
        }
        memmove(data_end + expand2, data_end, tail_len - expand2);
        memcpy(data_content, new_b64, new_b64_len);
    }
    printf("KASLR table: %u -> %u offsets, base64 %zu -> %zu bytes\n",
           dst_kt.count, new_total, old_b64_len, new_b64_len);
    free(new_b64);
    free(new_table);
    free(merged);
    free(seen.keys);
    free(seen.used);

    /* ---- Inject kext entries into PRELINK_INFO plist ---- */
    printf("\nInjecting PRELINK_INFO entries...\n");
    char *pi_ptr = (char *)(out + out_pi_off);
    size_t pi_len = 0;
    for (size_t q = out_pi_max - 1; q > 0; q--) {
        if (pi_ptr[q] != 0) { pi_len = q + 1; break; }
    }
    const char *array_key = strstr(pi_ptr, "<key>_PrelinkInfoDictionary</key>");
    const char *array_start = array_key ? strstr(array_key, "<array") : NULL;
    char *last_array_end = array_start ? (char *)xml_end(array_start) - 8 : NULL;
    if (!last_array_end) { fprintf(stderr, "Cannot find </array> in output plist\n"); return 1; }
    size_t space_after = out_pi_max - pi_len;
    if (total_insert >= space_after) {
        fprintf(stderr, "Not enough space in __PRELINK_INFO for kext entries (%zu needed, %zu available)\n",
                total_insert, space_after);
        return 1;
    }
    size_t tail_from_array = pi_len - (last_array_end - pi_ptr);
    memmove(last_array_end + total_insert, last_array_end, tail_from_array);
    size_t at = 0;
    for (int i = 0; i < ntargets; i++) {
        memcpy(last_array_end + at, targets[i].entry, strlen(targets[i].entry));
        at += strlen(targets[i].entry);
    }
    printf("Injected %zu bytes of plist entries\n", total_insert);

    /* ---- In-memory verification before writing ---- */
    printf("\nVerifying output in memory...\n");
    struct kernel vk;
    memset(&vk, 0, sizeof(vk));
    vk.data = out;
    vk.len = new_len;
    parse_kernel(&vk);
    if (getenv("KCTOOL_DEBUG_MAP")) fprintf(stderr, "verify: parsed kernel nseg=%d\n", vk.nseg);
    uint64_t vpi_off, vpi_max;
    char *vplist = find_prelink_info(&vk, &vpi_off, &vpi_max);
    if (getenv("KCTOOL_DEBUG_MAP")) fprintf(stderr, "verify: vplist=%p\n", (void*)vplist);
    if (!vplist) { fprintf(stderr, "Verification: no __PRELINK_INFO in output\n"); return 1; }
    int verify_fail = 0;
    for (int i = 0; i < ntargets; i++) {
        if (getenv("KCTOOL_DEBUG_MAP")) fprintf(stderr, "verify: target %s\n", targets[i].bundle_id);
        uint64_t la = 0, sz = 0, sa = 0, km = 0;
        if (targets[i].codeless) {
            char *d = extract_kext_dict(vplist, targets[i].bundle_id);
            if (!d) { fprintf(stderr, "Verification: codeless %s missing\n", targets[i].bundle_id); verify_fail = 1; }
            free(d);
        } else if (!find_kext_in_donor_plist(vplist, targets[i].bundle_id, &la, &sz, &sa, &km) ||
                   la != targets[i].pl.text_vm) {
            fprintf(stderr, "Verification: %s missing or wrong LoadAddr (%llx != %llx)\n",
                    targets[i].bundle_id, (unsigned long long)la,
                    (unsigned long long)targets[i].pl.text_vm);
            verify_fail = 1;
        }
    }
    int ndst_ids = 0;
    char (*dst_ids)[256] = collect_ids(dst_plist, &ndst_ids);
    int n_checked = 0, n_seg_checked = 0;
    for (int i = 0; i < ndst_ids; i++) {
        bool is_target = false;
        for (int k = 0; k < ntargets; k++) if (!strcmp(dst_ids[i], tids[k])) is_target = true;
        if (is_target) continue;
        if (getenv("KCTOOL_DEBUG_MAP")) fprintf(stderr, "verify: untouched %s\n", dst_ids[i]);
        char *d0 = extract_kext_dict(dst_plist, dst_ids[i]);
        if (getenv("KCTOOL_DEBUG_MAP")) fprintf(stderr, "verify: untouched %s d0=%p\n", dst_ids[i], (void*)d0);
        char *d1 = extract_kext_dict(vplist, dst_ids[i]);
        if (getenv("KCTOOL_DEBUG_MAP")) fprintf(stderr, "verify: untouched %s d1=%p\n", dst_ids[i], (void*)d1);
        if (!d0 || !d1 || strcmp(d0, d1)) {
            fprintf(stderr, "Verification: untouched kext dict changed: %s\n", dst_ids[i]);
            verify_fail = 1;
        }
        free(d0);
        free(d1);
        n_checked++;
        uint64_t la = 0, sz = 0, sa = 0, km = 0;
        /* KPI pseudo-kexts have no real segments (their LoadAddr points at a
         * stale on-disk header); dict comparison above is their only check. */
        if (!strncmp(dst_ids[i], "com.apple.kpi.", 14)) continue;
        if (find_kext_in_plist(dst_plist, dst_ids[i], &la, &sz, &sa, &km) && la) {
            struct kext_info ki2;
            memset(&ki2, 0, sizeof(ki2));
            parse_kext_segs(&dst, la, &ki2);
            for (int j = 0; j < ki2.nseg; j++) {
                struct seg_info *sg = &ki2.segs[j];
                if (!sg->filesize) continue;
                int64_t f0 = vm_to_fileoff(&dst, sg->vmaddr);
                int64_t f1 = vm_to_fileoff(&vk, sg->vmaddr);
                if (f0 < 0 || f1 < 0 || memcmp(dst.data + f0, out + f1, sg->filesize)) {
                    fprintf(stderr, "Verification: untouched kext segment changed: %s %s\n", dst_ids[i], sg->name);
                    verify_fail = 1;
                }
                n_seg_checked++;
            }
        }
    }
    printf("Untouched kexts checked: %d dicts, %d segments\n", n_checked, n_seg_checked);
    struct kaslr_table vkt;
    if (!parse_kaslr_table(&vk, &vkt)) { fprintf(stderr, "Verification: cannot parse output KASLR table\n"); return 1; }
    if (vkt.count != new_total) {
        fprintf(stderr, "Verification: KASLR count %u != expected %u\n", vkt.count, new_total);
        verify_fail = 1;
    }
    free(vkt.offsets);
    /* Changed-range report vs the thin dst (4 KiB blocks). */
    printf("Changed 4 KiB blocks vs dst (first block offset, count):\n");
    {
        size_t nblocks = (dst.len + 4095) / 4096;
        size_t run_start = (size_t)-1, run_len = 0;
        for (size_t b = 0; b < nblocks; b++) {
            size_t off = b * 4096, n = dst.len - off < 4096 ? dst.len - off : 4096;
            bool diff = memcmp(dst.data + off, out + off, n) != 0;
            if (diff && run_start == (size_t)-1) { run_start = off; run_len = 1; }
            else if (diff) run_len++;
            else if (run_start != (size_t)-1) {
                printf("  changed: fileoff %llx len %llx\n",
                       (unsigned long long)run_start, (unsigned long long)(run_len * 4096));
                run_start = (size_t)-1; run_len = 0;
            }
        }
        if (run_start != (size_t)-1)
            printf("  changed: fileoff %llx len %llx\n",
                   (unsigned long long)run_start, (unsigned long long)(run_len * 4096));
        printf("  appended tail: fileoff %llx len %llx\n",
               (unsigned long long)dst.len,
               (unsigned long long)(new_len - dst.len));
    }
    if (verify_fail) { fprintf(stderr, "Verification FAILED; no output written\n"); return 1; }
    printf("Verification passed\n");

    /* ---- Write output ---- */
    int outfd = open(argv[3], O_WRONLY | O_CREAT | O_EXCL, 0644);
    if (outfd < 0) { perror(argv[3]); return 1; }
    f = fdopen(outfd, "wb");
    if (!f) { perror(argv[3]); return 1; }
    if (fwrite(out, 1, new_len, f) != new_len) { perror("write output"); fclose(f); unlink(argv[3]); return 1; }
    if (fclose(f)) { perror("close output"); unlink(argv[3]); return 1; }

    printf("\nOutput written to %s (%zu bytes, thin Mach-O)\n", argv[3], new_len);
    printf("\nPlacement summary:\n");
    for (int i = 0; i < ntargets; i++) {
        struct target *t = &targets[i];
        if (t->codeless) { printf("  %s: codeless dict only\n", t->short_name); continue; }
        struct placement *pl = &t->pl;
        printf("  %s:\n", t->short_name);
        printf("    __TEXT       = %llx (fo %llx)\n", (unsigned long long)pl->text_vm, (unsigned long long)pl->text_fo);
        printf("    __TEXT_EXEC  = %llx (fo %llx)\n", (unsigned long long)pl->texec_vm, (unsigned long long)pl->texec_fo);
        printf("    __DATA       = %llx (fo %llx)\n", (unsigned long long)pl->data_vm, (unsigned long long)pl->data_fo);
        printf("    __DATA_CONST = %llx (fo %llx)\n", (unsigned long long)pl->dconst_vm, (unsigned long long)pl->dconst_fo);
        if (pl->has_scratch) printf("    scratch      = %llx (fo %llx)\n", (unsigned long long)pl->scratch_vm, (unsigned long long)pl->scratch_fo);
    }

    free(out);
    free(dst.data);
    free(src.data);
    return 0;
}
