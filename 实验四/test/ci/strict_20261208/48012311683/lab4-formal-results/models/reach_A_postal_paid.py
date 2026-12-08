mode_code: int = __VERIFIER_nondet_int()
free_flag: int = __VERIFIER_nondet_int()
freight_cents: int = __VERIFIER_nondet_int()
__ESBMC_assume(0 <= mode_code and mode_code <= 1)
__ESBMC_assume(0 <= free_flag and free_flag <= 1)
__ESBMC_assume(0 <= freight_cents and freight_cents <= 99999999)
is_postal: bool = mode_code == 1
free_shipping: bool = free_flag == 1

if is_postal and not free_shipping and freight_cents > 0:
    __ESBMC_cover(True)
