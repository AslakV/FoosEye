/* Two versions of the same functions in one library: for every 64-bit PC, and for PCs with AVX2 (since about 2013), which is faster */
#include <stdint.h>
#ifdef _WIN32
#define API __declspec(dllexport)
#else
#define API __attribute__((visibility("default")))
#endif
API int version(void) { return 1; }
#if defined(__x86_64__) || defined(_M_X64)
#include <cpuid.h>
API int avx2(void)
{
    unsigned a, b, c, d, lo, hi;
    if (!__get_cpuid(1, &a, &b, &c, &d) || !(c & (1u << 27)) || !(c & (1u << 12)))      /* the system keeps the wide registers; FMA */
        return 0;
    __asm__("xgetbv" : "=a"(lo), "=d"(hi) : "c"(0));
    if ((lo & 6) != 6 || !__get_cpuid_count(7, 0, &a, &b, &c, &d))
        return 0;
    return (b >> 5) & 1;
}
#else
API int avx2(void) { return 0; }
#endif
