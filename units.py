def kg_hr2mt_yr(kg_hr):
    """Convert kg / hr to megatonnes per year (Tg / yr)"""
    return kg_hr * 24 * 365 / 1e9


def mt_yr2kg_hr(mt_yr):
    """Inverse of kg_hr2mt_yr: megatonnes per year to kilograms per hour"""
    return mt_yr * 1e9 / (24 * 365)


def bcm2mt(bcm, ch4_frac=1):
    """BCM to megatonnes (Tg)
    Same as m3 to kg natural gas
    35.3145 cubic feet per cubic meter
    20.3 kg CH4 per cubic foot of natural gas
    Density of gas: 0.76 Kg/SCM
    Conversion factor is 0.7168945 * ch4_frac
    """

    return bcm * 35.3146667 * 1000000 * 20.3 / 1000 / 1000000 * ch4_frac


def kbd2ej(kbd):
    """Thousand barrels per day of oil (over a year) to exajoules (10^18 J)
    Based on empirical relationship between vars in Energy Institude dataset:
    (df_ei.oilcons_kbd / df_ei.oilcons_ej).describe()

    Updated using EDF calc for my region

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
    return kbd / 447.4343


def kbd2bbblyr(kbd):
    """Thousand barrels per day of oil to billion barrels per year

    1 kbd = 0.00036525 bbl/yr
    """
    return kbd * 365.25 / 1_000_000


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


def mmscmd2kg_hr(mmscmd, ch4_frac=1):
    """
    million metric standard cubic meters per day (mmscmd) to kg / hr

    Equates to 29870.32 * ch4_fraction
    """
    return bcm2mt(mmscmd / 1e3, ch4_frac) / 24 * 1e9


if __name__ == "__main__":
    # print(mt_yr2kg_hr(bcm2mt(0.13, 0.8)))

    # Units
    # print(mmscmd2kg_hr(0.008, ch4_frac=1))
    # print(mmscmd2kg_hr(0.3, ch4_frac=0.8))
    # AMAK project
    # print(kg_hr2mt_yr(mmscmd2kg_hr(3.8, ch4_frac=1)))

    # Units: m3 to kg natural gas (gas/hr req for 1 kW)
    # print(bcm2mt(0.210))
    # print(bcm2mt(200_000))

    # Units BCM / yr to tonnes / hr
    # Largest flare in world (Iraq)
    # print(bcm2mt(1.64) / 365.25 / 24 * 1e6)
    # print(bcm2mt(4.8))
    # largest MSAT detected BCM
    # print(bcm2mt(0.37, 0.8) / 365.25 / 24 * 1e6)
    # VNF detection limit
    # print(kg_hr2mt_yr(239))

    # print(kg_hr2mt_yr(6_200))

    ## For table
    print(mt_yr2kg_hr(bcm2mt(1, 0.8))/1e3)
    print(mt_yr2kg_hr(bcm2mt(0.0479, 0.8)) / 1e3)
    print(mt_yr2kg_hr(bcm2mt(0.0926, 0.8)) / 1e3)

    print(kg_hr2mt_yr(11168))
