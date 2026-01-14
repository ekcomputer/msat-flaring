def kg_hr2mt_yr(kg_hr):
    return kg_hr * 24 * 365 / 1e9


def bcm2mt(bcm, ch4_frac=1):
    """BCF to megatonnes
    Conversion factor is 0.7168945 * ch4_frac
    """
    return bcm * 35.3146667 * 1000000 * 20.3 / 1000 / 1000000 * ch4_frac


def kbd2ej(kbd):
    """Thousand barrels per day of oil to exajoules
    Based on:
    (df_ei.oilcons_kbd / df_ei.oilcons_ej).describe()

        count    104.000000
    mean     499.442810
    std       21.997490
    min      453.124764
    25%      486.217798
    50%      495.664861
    75%      509.808839
    max      601.615933
    dtype: float64
    """
    return kbd / 499


def kboe2mcm(kboe):
    """Thousand barrels of oil equivalent to thousand cubic meters

    https://newmedenergy.com/energy-calculator/
    Option to use 6,000 instead of 5658.5

    """
    return kboe * 5658.5 / 35.3146667


def kboe2gj(kboe):
    """Thousand barrels of oil equivalent to gigajoules

    See https://www.bp.com/content/dam/bp/business-sites/en/global/corporate/pdfs/energy-economics/statistical-review/bp-stats-review-2022-approximate-conversion-factors.pdf
    """
    return kboe * 6.119 * 1e3
