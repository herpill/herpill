"""HerPill's verified medication database.

This is the ONLY place where medical facts live. To edit a fact, edit it here.
Rules for editors:
  * never add a fact without checking the source;
  * never invent a URL: leave url="" until you have the real link;
  * source=None is shown in the app as "Source to be added".
"""
from dataclasses import asdict, dataclass, field
from typing import Literal, Optional

Level = Literal["none", "discuss", "important", "no-data", "self"]
Section = Literal["forWomen", "contraceptive", "pregnancy", "breastfeeding"]


@dataclass(frozen=True)
class Source:
    name: str
    url: str = ""


@dataclass(frozen=True)
class Statement:
    text: str
    source: Optional[Source] = None


@dataclass(frozen=True)
class ContraceptiveInteraction:
    level: Level
    text: str
    source: Optional[Source] = None


@dataclass(frozen=True)
class Drug:
    id: str
    name: str
    activeIngredient: str
    category: str
    aliases: tuple[str, ...]
    contraceptiveInteraction: ContraceptiveInteraction
    forWomen: tuple[Statement, ...] = ()
    pregnancy: Optional[Statement] = None
    breastfeeding: Optional[Statement] = None
    # Sections where the app must say "No data found".
    noDataFlags: tuple[Section, ...] = ()
    sources: tuple[Source, ...] = field(default=())

    def to_dict(self) -> dict:
        return asdict(self)


CDC_MEC = Source("CDC US Medical Eligibility Criteria for Contraceptive Use")
LACTMED = Source("LactMed")
FDA_2013 = Source("FDA Drug Safety Communication, 2013")

CONTRACEPTIVE_ID = "coc"

DRUGS: tuple[Drug, ...] = (
    Drug(
        id="coc",
        name="Combined oral contraceptive",
        activeIngredient="ethinylestradiol + progestin",
        category="Contraceptive",
        aliases=("birth control pill", "combined pill", "ethinylestradiol", "Yasmin", "Yarina",
                 "Regulon", "Rigevidon", "Microgynon", "Ярина", "Регулон", "Ригевидон",
                 "этинилэстрадиол"),
        contraceptiveInteraction=ContraceptiveInteraction(
            "self", "This is your contraceptive. HerPill checks your other medications against it."),
        noDataFlags=("pregnancy", "breastfeeding"),
    ),
    Drug(
        id="amoxicillin",
        name="Amoxicillin",
        activeIngredient="amoxicillin",
        category="Antibiotic",
        aliases=("Amoxil", "Flemoxin Solutab", "Ospamox", "amoxicillin trihydrate",
                 "Амоксициллин", "Флемоксин Солютаб", "Оспамокс"),
        contraceptiveInteraction=ContraceptiveInteraction(
            "none",
            "No clinically significant reduction of combined contraceptive effectiveness has been "
            "found for most antibiotics. Severe vomiting or diarrhea can reduce absorption.",
            CDC_MEC),
        pregnancy=Statement("Generally considered compatible with pregnancy. Discuss it with your doctor.", LACTMED),
        breastfeeding=Statement("Generally considered compatible with breastfeeding. Discuss it with your doctor.", LACTMED),
        noDataFlags=("forWomen",),
        sources=(CDC_MEC, LACTMED),
    ),
    Drug(
        id="sertraline",
        name="Sertraline",
        activeIngredient="sertraline",
        category="Antidepressant",
        aliases=("Zoloft", "Lustral", "Asentra", "Stimuloton", "sertraline hydrochloride",
                 "Сертралин", "Золофт", "Асентра", "Стимулотон"),
        contraceptiveInteraction=ContraceptiveInteraction(
            "none", "No established clinically significant interaction with combined contraceptives."),
        pregnancy=Statement("The decision must be individual and made together with a doctor."),
        breastfeeding=Statement("Infant exposure through breast milk is generally low.", LACTMED),
        # Evidence on response and dosing by sex is mixed or limited.
        noDataFlags=("forWomen",),
        sources=(LACTMED,),
    ),
    Drug(
        id="rifampin",
        name="Rifampin",
        activeIngredient="rifampin",
        category="Antibiotic",
        aliases=("rifampicin", "Rifadin", "Rimactane", "Рифампицин", "Рифадин"),
        contraceptiveInteraction=ContraceptiveInteraction(
            "important", "Can reduce the effectiveness of combined contraceptives.", CDC_MEC),
        noDataFlags=("forWomen", "pregnancy", "breastfeeding"),
        sources=(CDC_MEC,),
    ),
    Drug(
        id="st-johns-wort",
        name="St John's wort",
        activeIngredient="Hypericum perforatum",
        category="Supplement",
        aliases=("hypericum", "Saint John's wort", "Negrustin", "Deprim", "Зверобой",
                 "Негрустин", "Деприм"),
        contraceptiveInteraction=ContraceptiveInteraction(
            "important", "Can reduce the effectiveness of combined contraceptives."),
        noDataFlags=("forWomen", "pregnancy", "breastfeeding"),
    ),
    Drug(
        id="zolpidem",
        name="Zolpidem",
        activeIngredient="zolpidem",
        category="Sleep aid",
        aliases=("Ambien", "Ambien CR", "Stilnox", "Sanval", "zolpidem tartrate",
                 "Золпидем", "Санвал"),
        forWomen=(Statement(
            "The FDA recommended lower starting doses for women (5 mg immediate-release, 6.25 mg "
            "extended-release) because women clear zolpidem more slowly.", FDA_2013),),
        contraceptiveInteraction=ContraceptiveInteraction("no-data", ""),
        noDataFlags=("contraceptive", "pregnancy", "breastfeeding"),
        sources=(FDA_2013,),
    ),
)

BY_ID: dict[str, Drug] = {drug.id: drug for drug in DRUGS}
