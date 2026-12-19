"""Licence, citation and redistribution status per source. The export step
publishes a source's values only when `redistributable` is true."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SourceInfo:
    name: str
    url: str
    license: str
    redistributable: bool
    citation: str


SOURCES: dict[str, SourceInfo] = {
    "glottolog": SourceInfo(
        "Glottolog", "https://glottolog.org", "CC BY 4.0", True,
        "Hammarström, H., Forkel, R., Haspelmath, M. & Bank, S. Glottolog. Max Planck Institute for "
        "Evolutionary Anthropology. https://glottolog.org"),
    "worldbank": SourceInfo(
        "World Bank country and region classification", "https://api.worldbank.org/v2/country",
        "CC BY 4.0", True, "World Bank. World Bank Open Data API, country metadata."),
    "fineweb2": SourceInfo(
        "FineWeb2 language distribution", "https://huggingface.co/datasets/HuggingFaceFW/fineweb-2",
        "ODC-By 1.0", True, "Penedo, G. et al. (2025). FineWeb2. Hugging Face. arXiv:2506.20920."),
    "byol": SourceInfo(
        "BYOL language digital presence", "https://github.com/microsoft/byol", "MIT", True,
        "Zamir, S.W. et al. (2026). BYOL: Bring Your Own Language Into LLMs. arXiv:2601.10804."),
    "iso639_3": SourceInfo(
        "ISO 639-3 code tables", "https://iso639-3.sil.org", "SIL ISO 639-3 terms of use", True,
        "SIL International. ISO 639-3 code tables."),
    "equate": SourceInfo(
        "EQUATE AI Resources sub-index", "https://www.equate-index.ai", "CC BY-SA 4.0", True,
        "Occhini, G., Tanaka-Ishii, K., Barford, A., Tikochinski, R., Hu, S., Reichart, R., Zhou, Y., "
        "Miranda, L. J. V., Claus, H., Petti, U., Vulić, I., Debnath, R., & Korhonen, A. (2026). "
        "Artificial intelligence is creating a new global linguistic hierarchy. arXiv:2602.12018. "
        "EQUATE index: https://www.equate-index.ai/"),
    "joshi2020": SourceInfo(
        "Joshi et al. (2020) language taxonomy", "https://microsoft.github.io/linguisticdiversity/",
        "MIT (copy in microsoft/Vibhasha)", True,
        "Joshi, P., Santy, S., Budhiraja, A., Bali, K. & Choudhury, M. (2020). The State and Fate of "
        "Linguistic Diversity and Inclusion in the NLP World. ACL 2020."),
    "nllb2022": SourceInfo(
        "NLLB 2022 resource levels (Table 1)", "https://arxiv.org/abs/2207.04672", "CC BY-SA 4.0", True,
        "NLLB Team (2022). No Language Left Behind: Scaling Human-Centered Machine Translation. "
        "arXiv:2207.04672."),
    "omt": SourceInfo(
        "Meta parallel-data resource levels", "https://github.com/facebookresearch/bouquet", "MIT", True,
        "Meta AI. BOUQuET evaluation suite, resource_levels.py."),
    "opus": SourceInfo(
        "OPUS parallel corpus metadata", "https://opus.nlpl.eu", "Metadata; counts only", True,
        "Tiedemann, J. (2012). Parallel Data, Tools and Interfaces in OPUS. LREC 2012."),
    "urielplus": SourceInfo(
        "URIEL+", "https://github.com/LeeLanguageLab/URIELPlus", "CC BY-SA 4.0", True,
        "Khan, A. et al. (2025). URIEL+: Enhancing Linguistic Inclusion and Usability in a Typological "
        "and Multilingual Knowledge Base. COLING 2025."),
    "undata_pop_language": SourceInfo(
        "UN Demographic Yearbook, population by language", "https://data.un.org/Data.aspx?d=POP&f=tableCode%3a27",
        "UNdata terms: free to use with citation", True,
        "United Nations Statistics Division. Demographic Yearbook, table 27: Population by language, "
        "sex and urban/rural residence. UNdata."),
}
