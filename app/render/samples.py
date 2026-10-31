"""Render fixtures.

Brand values here are PLACEHOLDERS and stay that way. The product is meant to
work for any reporter, not one person — `Reporter` is fully parameterised and a
real identity is seeded per-reporter from the DB. Never hardcode a real name,
phone or brand anywhere outside a fixture.

Photos are synthetic (app/render/fixtures.py), generated on demand — there is no
reference pamphlet in the repo any more.
"""

from __future__ import annotations

from datetime import date

from app.render.fixtures import photo_paths, portrait_path
from app.render.models import (
    Advertiser,
    Badhai,
    Category,
    Condolence,
    MandiRow,
    NewsItem,
    Pamphlet,
    Photo,
    Reporter,
    VacancyDetail,
)

# Pitfall #1: conjuncts must shape correctly. Render this and eyeball it.
CONJUNCT_PROBE = "क्ष त्र ज्ञ द्व श्री हिं द्वि र्क कर्त्ता विद्वान् राष्ट्र"

SAMPLE_REPORTER = Reporter(
    brand_name="NAGAR UPDATE",
    brand_suffix="NEWS",
    tagline="10 वर्षों से क्षेत्र में लगातार नम्बर#1",
    name="अनिल कुमार शर्मा",
    designation="चीफ एडिटर",
    place="नगर",
    phone="90000 00000",
    photo=None,
    badge_text="नगर अपडेट",
    group_link="https://chat.whatsapp.com/example",
)

# Only ever used by the ad-system tests and the rate card. A pamphlet does NOT
# get an advertiser unless a real `advertisers` record covers that day — most
# days have no ad sold, and a placeholder ad in a live pamphlet is worse than
# no ad at all.
SAMPLE_ADVERTISER = Advertiser(
    kicker="विज्ञापनदाता द्वारा संचालित ...",
    code="IT-GK Code : 00000000",
    name="SAMPLE",
    name_accent="COMPUTERS",
    tagline="An Excellent Institute for Computer Education",
    services=["RS-CIT", "TALLY", "BASIC", "DTP", "PGDCA", "INTERNET", "C/C++", "HTML"],
    offer="कम्प्यूटर सीखना है?\nयहीं आइए",
    contact_name="सैम्पल नाम",
    phone="90000 00000",
    address="पता : बस स्टैण्ड के पीछे, नगर",
)

BODY_MEDIUM = (
    "एक पेड़ मां के नाम और हरियालो राजस्थान कार्यक्रम के अंतर्गत आज ग्राम पंचायत में "
    "वृक्षारोपण का कार्यक्रम किया गया। कार्यक्रम में मंडल अध्यक्ष, महामंत्री, एसडीएम सहित "
    "युवा मोर्चा मंडल अध्यक्ष, स्कूलों के छात्र-छात्राएं और अन्य कार्यकर्ता उपस्थित रहे। "
    "सभी ने पौधों की देखभाल का संकल्प लिया।"
)

BODY_SHORT = (
    "ग्राम पंचायत में आज वृक्षारोपण कार्यक्रम आयोजित हुआ। "
    "अधिकारियों और ग्रामीणों ने मिलकर पौधे लगाए।"
)

BODY_LONG = BODY_MEDIUM + (
    " इस अवसर पर उपस्थित अधिकारियों ने कहा कि पर्यावरण संरक्षण आज की सबसे बड़ी "
    "आवश्यकता है, और हर नागरिक को कम से कम एक पौधा लगाकर उसकी देखभाल करनी चाहिए। "
    "कार्यक्रम के अंत में सभी प्रतिभागियों को पौधे वितरित किए गए तथा उन्हें वृक्षों के "
    "महत्व के बारे में विस्तार से जानकारी दी गई। ग्रामीणों ने इस पहल की सराहना की और "
    "आगे भी ऐसे आयोजनों में बढ़-चढ़कर भाग लेने का भरोसा दिलाया।"
)


def _photos(count: int) -> list[Photo]:
    return [Photo(src=str(p)) for p in photo_paths(count)]


def sample_pamphlet(
    photo_count: int = 3,
    body: str = BODY_MEDIUM,
    headline: str = "ग्राम पंचायत में वृक्षारोपण कार्यक्रम",
    with_ad: bool = False,
    category: Category = Category.GENERAL,
) -> Pamphlet:
    return Pamphlet(
        reporter=SAMPLE_REPORTER,
        item=NewsItem(
            headline=headline,
            body=body,
            location_tag="पचेवर",
            category=category,
            published_on=date(2026, 8, 11),
            photos=_photos(photo_count),
        ),
        advertiser=SAMPLE_ADVERTISER if with_ad else None,
    )


def _item(**kw) -> NewsItem:
    kw.setdefault("published_on", date(2026, 8, 11))
    return NewsItem(**kw)


def _wrap(item: NewsItem, advertiser: Advertiser | None = None) -> Pamphlet:
    """No advertiser by default — the footer is sold inventory, not decoration."""
    return Pamphlet(reporter=SAMPLE_REPORTER, item=item, advertiser=advertiser)


def sample_crime() -> Pamphlet:
    return _wrap(_item(
        category=Category.CRIME,
        headline="बाइक और ट्रैक्टर की टक्कर, दो घायल",
        body=(
            "कस्बे के मुख्य मार्ग पर देर शाम एक बाइक और ट्रैक्टर की आमने-सामने टक्कर हो गई। "
            "हादसे में दो लोग घायल हो गए, जिन्हें सामुदायिक स्वास्थ्य केंद्र पहुंचाया गया। "
            "पुलिस ने मौके पर पहुंचकर यातायात बहाल कराया तथा मामले की जांच शुरू कर दी है।"
        ),
        location_tag="मालपुरा",
        photos=_photos(2),
    ))


def sample_politics() -> Pamphlet:
    return _wrap(_item(
        category=Category.POLITICS,
        headline="विकास कार्यों का शिलान्यास, जनसभा आयोजित",
        body=(
            "क्षेत्र में सड़क एवं पेयजल से जुड़े विकास कार्यों का शिलान्यास किया गया। "
            "इस अवसर पर आयोजित जनसभा में जनप्रतिनिधियों ने क्षेत्र की समस्याओं के शीघ्र "
            "समाधान का आश्वासन दिया। बड़ी संख्या में ग्रामीण उपस्थित रहे।"
        ),
        location_tag="टोडारायसिंह",
        photos=_photos(3),
    ))


def sample_shraddhanjali() -> Pamphlet:
    return _wrap(_item(
        category=Category.SHRADDHANJALI,
        headline="भावपूर्ण श्रद्धांजलि",
        body=(
            "आपका सरल स्वभाव और समाज सेवा सदैव स्मरणीय रहेगी। "
            "ईश्वर दिवंगत आत्मा को शांति एवं परिजनों को यह दुःख सहन करने की शक्ति प्रदान करें।"
        ),
        condolence=Condolence(
            person_name="स्व. रामप्रसाद जी",
            portrait=str(portrait_path()),
            age=72,
            passed_on=date(2026, 8, 9),
            submitted_by="समस्त ग्रामवासी",
        ),
    ))


def sample_badhai() -> Pamphlet:
    return _wrap(_item(
        category=Category.BADHAI,
        headline="हार्दिक शुभकामनाएं",
        body=(
            "आपके उज्ज्वल भविष्य, उत्तम स्वास्थ्य और दीर्घायु की कामना करते हैं। "
            "आपकी सफलता क्षेत्र के युवाओं के लिए प्रेरणा है।"
        ),
        badhai=Badhai(
            person_name="सुरेश कुमार",
            occasion="प्रशासनिक सेवा में चयन पर",
            portrait=str(portrait_path()),
            from_whom="समस्त परिजन एवं मित्रगण",
        ),
    ))


def sample_mandi() -> Pamphlet:
    return _wrap(_item(
        category=Category.MANDI_BHAV,
        headline="मालपुरा कृषि उपज मंडी",
        mandi_rows=[
            MandiRow(crop="गेहूं", min_price=2350, max_price=2680),
            MandiRow(crop="सरसों", min_price=5100, max_price=5640),
            MandiRow(crop="चना", min_price=5400, max_price=6250),
            MandiRow(crop="जौ", min_price=1850, max_price=2100),
            MandiRow(crop="बाजरा", min_price=2200, max_price=2450),
            MandiRow(crop="मक्का", min_price=1950, max_price=2280),
            MandiRow(crop="मूंग", min_price=7100, max_price=8300),
            MandiRow(crop="ग्वार", min_price=4800, max_price=5250),
            MandiRow(crop="तिल", min_price=11500, max_price=13200),
        ],
    ))


def sample_vacancy() -> Pamphlet:
    return _wrap(_item(
        category=Category.VACANCY,
        headline="ग्राम पंचायत सहायक भर्ती",
        vacancy=VacancyDetail(
            post="पंचायत सहायक",
            department="पंचायती राज विभाग",
            seats="24 पद",
            qualification="12वीं उत्तीर्ण एवं कंप्यूटर प्रमाणपत्र",
            last_date="30 अगस्त 2026",
            apply_note="आवेदन पंचायत समिति कार्यालय में जमा करें",
        ),
        photos=_photos(1),
    ))


CATEGORY_SAMPLES = {
    Category.GENERAL: sample_pamphlet,
    Category.CRIME: sample_crime,
    Category.POLITICS: sample_politics,
    Category.SHRADDHANJALI: sample_shraddhanjali,
    Category.BADHAI: sample_badhai,
    Category.MANDI_BHAV: sample_mandi,
    Category.VACANCY: sample_vacancy,
}
