def kg_hr2mt_yr(kg_hr):
    return kg_hr * 24 * 365 / 1e9


def bcm2mt(bcm, ch4_frac=1):
    """BCF to megatonnes"""
    return bcm * 35.315 * 1000000 * 20.3 / 1000 / 1000000 * ch4_frac
