from datetime import date

from app.domains.oil_price.schemas import (
    FuelGrade,
    LocalNotice,
    NationalNotice,
    effective_at_midnight,
)


def local_notice(day: str, url: str, prices: dict[FuelGrade, int]) -> LocalNotice:
    announced_on = date.fromisoformat(day)
    return LocalNotice(
        announced_on=announced_on,
        effective_at=effective_at_midnight(announced_on),
        source_url=url,
        prices=prices,
    )


LOCAL_SEED = {
    "beijing": [
        local_notice(
            "2026-11-26",
            "https://fgw.beijing.gov.cn/fgwzwgk/2024zcwj/bwqtwj/202611/t20261126_4958701.htm",
            {"89": 750, "92": 802, "95": 854, "0": 774, "-10": 820, "-20": 859, "-35": 890},
        ),
        local_notice(
            "2026-11-12",
            "https://fgw.beijing.gov.cn/fgwzwgk/2024zcwj/bwqtwj/202611/t20261112_4943633.htm",
            {"89": 784, "92": 837, "95": 891, "0": 811, "-10": 859, "-20": 900, "-35": 933},
        ),
    ],
    "shanghai": [
        local_notice(
            "2026-11-26",
            "https://www.shanghai.gov.cn/nw12344/20261126/f64d548031024a60872baa91bc42bdbe.html",
            {"89": 744, "92": 798, "95": 849, "0": 767, "-10": 813},
        ),
        local_notice(
            "2026-11-12",
            "https://www.shanghai.gov.cn/nw12344/20261112/e4221db00932431abafb5866b8f6c4c3.html",
            {"89": 777, "92": 833, "95": 887, "0": 803, "-10": 851},
        ),
    ],
    "guangdong": [
        local_notice(
            "2026-11-26",
            "https://drc.gd.gov.cn/ywgg/content/post_4985529.html",
            {"89": 746, "92": 804, "95": 871, "0": 769},
        ),
        local_notice(
            "2026-11-12",
            "https://drc.gd.gov.cn/ywgg/content/post_4979520.html",
            {"89": 779, "92": 839, "95": 909, "0": 806},
        ),
    ],
    "sichuan-first": [
        local_notice(
            "2026-11-26",
            "https://fgw.sc.gov.cn/sfgw/tzgg/2026/11/26/f4ae17e133aa4de8b7b9b036b45d417f.shtml",
            {"89": 753, "92": 811, "95": 867, "0": 773, "-10": 820, "-20": 850},
        ),
        local_notice(
            "2026-11-12",
            "https://fgw.sc.gov.cn/sfgw/tzgg/2026/11/12/b5b4f1c9359a4455a8f314f71fc264a4.shtml",
            {"89": 785, "92": 846, "95": 904, "0": 809, "-10": 858, "-20": 889},
        ),
    ],
    "zhejiang": [
        local_notice(
            "2026-11-26",
            "https://fzggw.zj.gov.cn/col/col1632199/cpyjg/art/2026/art_6bc9062b06be4b61b6a7549c8c7099b1.html",
            {"89": 740, "92": 799, "95": 849, "0": 767, "-10": 813},
        ),
        local_notice(
            "2026-11-12",
            "https://fzggw.zj.gov.cn/col/col1632199/cpyjg/art/2026/art_0ab908e911ef4e62a0bb7d9d67869388.html",
            {"89": 773, "92": 834, "95": 887, "0": 803, "-10": 852},
        ),
    ],
    "chongqing": [
        local_notice(
            "2026-11-26",
            "https://fzggw.cq.gov.cn/zwgk/zfxxgkml/jgxx/jgzc/202611/t20261126_16478595.html",
            {"89": 764, "92": 808, "95": 853, "0": 775, "-10": 822},
        ),
        local_notice(
            "2026-11-12",
            "https://fzggw.cq.gov.cn/zwgk/zfxxgkml/jgxx/jgzc/202611/t20261112_16402518.html",
            {"89": 797, "92": 843, "95": 890, "0": 811, "-10": 860},
        ),
    ],
    "hubei": [
        local_notice(
            "2026-11-26",
            "https://www.wuhan.gov.cn/zwgk/tzgg/202611/t20261127_2885719.shtml",
            {"92": 803, "95": 859, "0": 768},
        ),
        local_notice(
            "2026-11-12",
            "https://www.wuhan.gov.cn/hdjl/rdhy/202611/t20261112_2879127.shtml",
            {"92": 838, "95": 897, "0": 804},
        ),
    ],
    "jiangsu": [
        local_notice(
            "2026-11-26",
            "https://fzggw.jiangsu.gov.cn/art/2026/11/26/art_284_11865992.html",
            {"89": 748, "92": 799, "95": 849, "0": 765, "-10": 811},
        ),
        local_notice(
            "2026-11-12",
            "https://fzggw.jiangsu.gov.cn/art/2026/11/12/art_284_11859186.html",
            {"89": 781, "92": 834, "95": 887, "0": 801, "-10": 849},
        ),
    ],
}


def national_notice(day: str, article_id: str, gasoline: int, diesel: int) -> NationalNotice:
    announced_on = date.fromisoformat(day)
    return NationalNotice(
        announced_on=announced_on,
        effective_at=effective_at_midnight(announced_on),
        source_url=f"https://www.ndrc.gov.cn/xwdt/xwfb/{announced_on:%Y%m}/{article_id}.html",
        outcome="up" if gasoline > 0 else "down" if gasoline < 0 else "unchanged",
        gasoline_yuan_per_ton=gasoline,
        diesel_yuan_per_ton=diesel,
    )


NATIONAL_SEED = [
    national_notice("2026-11-26", "t20261126_1409082", -440, -425),
    national_notice("2026-11-12", "t20261112_1408795", -645, -625),
    national_notice("2026-10-29", "t20261029_1408449", 345, 335),
    national_notice("2026-10-15", "t20261015_1408170", 0, 0),
]
