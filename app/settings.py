"""Format ayarları: arayüzdeki seçimler ve yazılan kurallar bu modele çevrilir."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Case = Literal["upper", "lower"]


class FormatSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    keyword_case: Case = Field("upper", description="Anahtar kelime ve fonksiyon harfi: upper=büyük, lower=küçük")
    table_case: Case = Field("lower", description="Tablo adı ve tablo takma adı harfi: upper=büyük, lower=küçük")
    column_case: Case = Field("lower", description="Kolon adı harfi: upper=büyük, lower=küçük")
    indent_type: Literal["space", "tab"] = Field("space", description="Girinti türü: space=boşluk, tab=sekme")
    indent_size: int = Field(4, ge=1, le=8, description="Bir girinti seviyesindeki boşluk sayısı")
    column_per_line: bool = Field(True, description="Her kolon ayrı satırda mı")
    comma_position: Literal["leading", "trailing"] = Field("leading", description="Virgülün yeri: leading=satır başı, trailing=satır sonu")
    clause_newline: bool = Field(True, description="SELECT, FROM, WHERE, GROUP BY, ORDER BY yeni satırda mı başlar")
    join_newline: bool = Field(True, description="Her JOIN yeni satırda mı")
    on_newline: bool = Field(True, description="JOIN'in ON koşulu alt satırda mı")
    andor_position: Literal["leading", "trailing"] = Field("leading", description="AND ve OR'un yeri: leading=satır başı, trailing=satır sonu")
    andor_indent: int = Field(1, ge=0, le=3, description="AND ve OR satırının WHERE'e göre girinti seviyesi; 0=aynı hizada")
    column_as: bool = Field(True, description="Kolon takma adından önce AS yazılsın mı")
    max_line: int = Field(120, ge=60, le=200, description="En fazla satır uzunluğu (karakter)")
    where_1_1: bool = Field(True, description="WHERE içinde iki ya da daha fazla koşul varsa WHERE 1=1 kullanılsın mı")


FIXED_RULES = {
    "F09": "Yorumlar ve optimizer hint'leri korunur",
    "F10": "Çift tırnaklı adlara ve metin değerlerine dokunulmaz",
    "F11": "Tablo takma adında AS yazılmaz (Oracle kabul etmez)",
}


def describe(s: FormatSettings) -> dict[str, str]:
    """Ayarı kural metnine çevirir; ekrandaki metin her zaman gerçek ayarı anlatır."""
    case = {"upper": "büyük", "lower": "küçük"}
    place = {"leading": "başında", "trailing": "sonunda"}
    comma = f"virgül satır {place[s.comma_position]}"
    level = "WHERE ile aynı hizada" if s.andor_indent == 0 else f"{s.andor_indent} seviye indentli"
    return {
        "F01": f"Anahtar kelimeler ve fonksiyonlar {case[s.keyword_case]} harf",
        "F02": f"Tablo adları {case[s.table_case]} harf, kolon adları {case[s.column_case]} harf",
        "F03": "Bir girinti seviyesi " + ("1 tab" if s.indent_type == "tab" else f"{s.indent_size} boşluk"),
        "F04": f"Her kolon ayrı satırda, {comma}" if s.column_per_line else f"Kolonlar aynı satırda; satır bölünürse {comma}",
        "F05": "SELECT, FROM, WHERE, GROUP BY, ORDER BY " + ("yeni satırda başlar" if s.clause_newline else "aynı satırda devam eder"),
        "F06": f"Her JOIN {'yeni' if s.join_newline else 'aynı'} satırda, ON {'alt' if s.on_newline else 'aynı'} satırda; "
               f"AND ve OR satır {place[s.andor_position]}, {level}",
        "F07": "Kolon takma adında AS " + ("yazılır" if s.column_as else "eklenmez"),
        "F08": f"Satır en fazla {s.max_line} karakter",
        "F12": "İki ya da daha fazla koşulda WHERE 1=1 " + ("kullanılır" if s.where_1_1 else "eklenmez"),
    }


def changes(old: FormatSettings, new: FormatSettings) -> dict[str, list]:
    a, b = old.model_dump(), new.model_dump()
    return {k: [a[k], b[k]] for k in a if a[k] != b[k]}
