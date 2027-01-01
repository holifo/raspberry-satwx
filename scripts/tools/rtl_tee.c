/* A copy of what the RTL-SDR sends, written to a file while SatDump receives a pass (v1.17.0,
 * keep_raw_recordings). SatDump 1.2.3 can decode live or record, not both, so this small library is
 * loaded in front of librtlsdr (LD_PRELOAD, scripts/common.sh raw_tee_lib) and looks over its
 * shoulder: the dongle, its settings and the samples SatDump gets stay exactly as they are.
 *
 *   SW1_TEE_FILE   the file to write (unsigned 8-bit I/Q, as the dongle sends it)
 *   SW1_TEE_MAX    stop after this many bytes
 *
 * The samples go through a 32 MB buffer to a thread of their own: a slow disk costs the copy some
 * samples (counted on stderr), never the reception.
 * Built on the station: gcc -shared -fPIC -O2 -o rtl_tee.so rtl_tee.c -ldl -lpthread
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <fcntl.h>
#include <link.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

typedef void (*cb_t)(unsigned char *buf, uint32_t len, void *ctx);
typedef int (*read_async_t)(void *dev, cb_t cb, void *ctx, uint32_t num, uint32_t len);

#define RING (32u << 20)
static unsigned char *ring;
static uint64_t put, got, lost, written, max_bytes;
static int fd = -1, closing;
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t more = PTHREAD_COND_INITIALIZER;
static pthread_t writer;
static cb_t real_cb;

static void *write_out(void *arg)
{
    (void)arg;
    for (;;) {
        pthread_mutex_lock(&lock);
        while (put == got && !closing)
            pthread_cond_wait(&more, &lock);
        uint64_t n = put - got;
        pthread_mutex_unlock(&lock);
        if (!n)
            return NULL;                            /* closing, everything written */
        uint64_t at = got % RING;
        if (n > RING - at)
            n = RING - at;
        if (n > (1u << 20))
            n = 1u << 20;
        ssize_t w = fd >= 0 ? write(fd, ring + at, n) : (ssize_t)n;
        if (w <= 0) {                               /* disk full or gone: the copy ends here */
            perror("rtl_tee: writing stopped");
            close(fd);
            fd = -1;
            w = n;
        } else if (fd >= 0) {
            written += w;
            if (written >> 23 != (written - w) >> 23)       /* every 8 MB: to the disk, out of memory */
                sync_file_range(fd, 0, 0, SYNC_FILE_RANGE_WRITE);
        }
        pthread_mutex_lock(&lock);
        got += w;
        pthread_mutex_unlock(&lock);
    }
}

static void tee_cb(unsigned char *buf, uint32_t len, void *ctx)
{
    real_cb(buf, len, ctx);                         /* SatDump first */
    pthread_mutex_lock(&lock);
    if (put + len <= max_bytes) {
        if (len <= RING - (put - got)) {
            uint64_t at = put % RING, a = len < RING - at ? len : RING - at;
            memcpy(ring + at, buf, a);
            memcpy(ring, buf + a, len - a);
            put += len;
            pthread_cond_signal(&more);
        } else {
            lost += len;
        }
    }
    pthread_mutex_unlock(&lock);
}

/* librtlsdr comes in with a SatDump plugin, where RTLD_NEXT does not look: found by its name */
static int find_lib(struct dl_phdr_info *info, size_t size, void *out)
{
    (void)size;
    const char *base = strrchr(info->dlpi_name, '/');
    if (strncmp(base ? base + 1 : info->dlpi_name, "librtlsdr.so", 12))
        return 0;
    *(void **)out = dlopen(info->dlpi_name, RTLD_LAZY | RTLD_NOLOAD);
    return *(void **)out != NULL;
}

int rtlsdr_read_async(void *dev, cb_t cb, void *ctx, uint32_t num, uint32_t len)
{
    void *lib = NULL;
    dl_iterate_phdr(find_lib, &lib);
    read_async_t real = (read_async_t)dlsym(lib ? lib : RTLD_NEXT, "rtlsdr_read_async");
    if (!real) {
        fprintf(stderr, "rtl_tee: no librtlsdr\n");
        return -1;
    }
    const char *file = getenv("SW1_TEE_FILE"), *max = getenv("SW1_TEE_MAX");
    if (!file || !*file || ring || !(ring = malloc(RING)))
        return real(dev, cb, ctx, num, len);
    max_bytes = max ? strtoull(max, NULL, 10) : 0;
    fd = open(file, O_WRONLY | O_CREAT | O_TRUNC, 0600);
    if (fd < 0 || pthread_create(&writer, NULL, write_out, NULL)) {
        perror("rtl_tee");
        return real(dev, cb, ctx, num, len);
    }
    real_cb = cb;
    int r = real(dev, tee_cb, ctx, num, len);
    pthread_mutex_lock(&lock);
    closing = 1;
    pthread_cond_signal(&more);
    pthread_mutex_unlock(&lock);
    pthread_join(writer, NULL);
    if (fd >= 0)
        close(fd);
    fprintf(stderr, "rtl_tee: %llu bytes written, %llu lost\n", (unsigned long long)written, (unsigned long long)lost);
    return r;
}
