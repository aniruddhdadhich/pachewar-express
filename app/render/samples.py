"""Render fixtures.

Brand values here are PLACEHOLDERS, not the client's live identity — that gets
seeded from the DB once the brand is decided. Photos are cropped out of
asset/reference/sample.jpeg purely as test material.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from app.render.models import Advertiser, Category, NewsItem, Pamphlet, Photo, Reporter

REF = Path(__file__).resolve().parents[2] / "asset" / "reference" / "photos"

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
    photo=str(REF / "reporter.jpg"),
    badge_text="नगर अपडेट",
    channel_link="whatsapp.com/channel/example",
)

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


def sample_pamphlet(
    photo_count: int = 3,
    body: str = BODY_MEDIUM,
    headline: str = "ग्राम पंचायत में वृक्षारोपण कार्यक्रम",
    with_ad: bool = True,
) -> Pamphlet:
    available = [REF / "photo_1.jpg", REF / "photo_2.jpg", REF / "photo_3.jpg"]
    # Cycle the three available crops to fill a 4-photo layout.
    photos = [Photo(src=str(available[i % len(available)])) for i in range(photo_count)]

    return Pamphlet(
        reporter=SAMPLE_REPORTER,
        item=NewsItem(
            headline=headline,
            body=body,
            location_tag="पचेवर",
            category=Category.GENERAL,
            published_on=date(2026, 8, 11),
            photos=photos,
        ),
        advertiser=SAMPLE_ADVERTISER if with_ad else None,
    )
