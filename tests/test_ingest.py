"""Chunking AFS regulation pages from av.se into one chunk per paragraph (§)."""

import pytest

from rag_eval_lab.ingest import parse_chunks

# Mirrors the markup on av.se's regulation pages (checked 2026-12-02).
CHAPTERED = """
<div class="document"><div class="preamble"><p>Arbetsmiljöverket föreskriver följande.</p></div>
<div class="rules">
<h2 id="1kap">1&nbsp;kap. Allmänna bestämmelser</h2>
<h3 id="1kapsyfte">Syfte</h3>
<span id="1kapsyfte1§" class="section-sign">1&nbsp;§</span>
<div class="paragraph"><p>&nbsp;Arbetsgivaren ska se till att lokaler är lämpliga.</p></div>
<ol class="provisionlist"><li>golv ska vara halkfria,</li><li>trappor ska ha räcken.</li></ol>
<div class="general-recommendation"><div class="h2">Allmänna råd</div>
<div class="paragraph"><p>Bedömningen bör göras tillsammans med skyddsombudet.</p></div></div>
<h3 id="1kapdef">Definitioner</h3>
<span id="1kapdef2a§" class="section-sign">2 a&nbsp;§</span>
<div class="paragraph"><p>Med <em>arbetsplats</em> avses varje plats där arbete utförs.</p></div>
<div class="paragraph"><p>Mer finns i standarden<br>SS-EN&nbsp;1838:2013.</p></div>
<h2 id="2kap">2&nbsp;kap. Klimat</h2>
<span class="provisioncmsurl"><a href="/stod" class="arrow">Stöd och verktyg: Klimat på jobbet</a></span>
<h4 id="2kaptemp">Temperatur</h4>
<h5 id="2kaptempinne">Inomhus</h5>
<span id="2kap1§" class="section-sign">1&nbsp;§</span>
<div class="paragraph"><p>Temperaturen ska vara lämplig.</p></div>
<div class="paragraph"><div class="provision__dialog-wrapper"><button class="provision__closedialog">Stäng</button>
<div class="provision__dialog"><div class="provision__table-overlay"></div><table class="provision__table">
<tr><th><div class="paragraph"><p>Begrepp</p></div></th><th><div class="paragraph"><p>Betydelse</p></div></th></tr>
<tr><td><div class="paragraph"><p>Lätt arbete</p></div></td><td><div class="paragraph"><p>20 °C</p></div></td></tr>
</table></div></div><button class="provision__table provision__opendialog">Visa hela tabellen</button></div>
<figure><img src="fig.png" alt="Bild"><figcaption>Figur 1. Skyddad illustration</figcaption></figure>
</div>
<div class="transitionalregulations"><p>Denna författning träder i kraft den 1 januari 2025.</p></div>
<div class="appendices"><h2>Bilaga 1</h2><span class="section-sign">1&nbsp;§</span>
<div class="paragraph"><p>Upphovsrätten till standarden tillhör SIS.</p></div></div>
</div>
"""

UNCHAPTERED = """
<div class="rules"><h2 id="syfte">Syfte</h2>
<span id="syfte1§" class="section-sign">1&nbsp;§</span><div class="paragraph"><p>Föreskrifternas syfte.</p></div>
<span id="syfte2§" class="section-sign">2&nbsp;§</span><div class="paragraph"><p>Mer text.</p></div></div>
"""


def by_id(chunks):
    return {c["id"]: c for c in chunks}


def test_one_chunk_per_paragraph_with_chapter_in_the_id():
    ids = [c["id"] for c in parse_chunks("afs-2023-12", CHAPTERED)]
    assert ids == ["afs-2023-12:kap1:1§", "afs-2023-12:kap1:2a§", "afs-2023-12:kap2:1§"]


def test_regulation_without_chapters_has_no_chapter_in_the_id():
    ids = [c["id"] for c in parse_chunks("afs-2023-1", UNCHAPTERED)]
    assert ids == ["afs-2023-1:1§", "afs-2023-1:2§"]


def test_chunk_keeps_source_section_and_heading():
    c = by_id(parse_chunks("afs-2023-12", CHAPTERED))["afs-2023-12:kap1:2a§"]
    assert c["doc"] == "afs-2023-12"
    assert c["chapter"] == 1
    assert c["section"] == "2a"
    assert c["heading"] == "Definitioner"
    assert c["url"] == (
        "https://www.av.se/arbetsmiljoarbete-och-inspektioner/publikationer/"
        "foreskrifter/afs-202312/#1kapdef2a§"
    )


def test_paragraph_text_includes_lists_and_general_recommendations():
    text = by_id(parse_chunks("afs-2023-12", CHAPTERED))["afs-2023-12:kap1:1§"]["text"]
    assert "Arbetsgivaren ska se till att lokaler är lämpliga." in text
    assert "golv ska vara halkfria," in text
    assert "Allmänna råd" in text
    assert "Bedömningen bör göras tillsammans med skyddsombudet." in text
    assert "\xa0" not in text
    assert (
        "lämpliga.\ngolv ska vara halkfria,\ntrappor" in text
    )  # blocks never run together
    assert (
        "Definitioner" not in text
    )  # the next section's heading belongs to it, not here


def test_text_is_prefixed_with_section_and_heading_for_context():
    text = by_id(parse_chunks("afs-2023-12", CHAPTERED))["afs-2023-12:kap1:2a§"]["text"]
    assert text.startswith("AFS 2023:12, 1 kap. 2 a §. Definitioner\n")


def test_tables_such_as_definitions_are_kept_but_buttons_and_figures_dropped():
    # On av.se a table sits only inside the popup dialog markup (checked on all 4 pages, 2026-12-02).
    text = by_id(parse_chunks("afs-2023-12", CHAPTERED))["afs-2023-12:kap2:1§"]["text"]
    assert "Begrepp\nBetydelse\nLätt arbete\n20 °C" in text
    assert "Visa hela tabellen" not in text
    assert "Stäng" not in text
    assert "Skyddad illustration" not in text


def test_preamble_transitional_provisions_and_appendices_are_excluded():
    all_text = " ".join(c["text"] for c in parse_chunks("afs-2023-12", CHAPTERED))
    assert "föreskriver följande" not in all_text
    assert "träder i kraft" not in all_text
    assert "SIS" not in all_text


def test_duplicate_section_ids_fail_loudly():
    html = (
        '<div class="rules">'
        + '<span class="section-sign">1 §</span><p>x</p>' * 2
        + "</div>"
    )
    with pytest.raises(ValueError, match="duplicate"):
        parse_chunks("afs-2023-1", html)


def test_page_without_rules_fails_loudly():
    with pytest.raises(ValueError, match="no paragraphs"):
        parse_chunks("afs-2023-1", "<html><body>Sidan finns inte</body></html>")


def test_deepest_heading_names_the_next_section_and_never_trails_the_previous_one():
    chunks = by_id(parse_chunks("afs-2023-12", CHAPTERED))
    assert chunks["afs-2023-12:kap2:1§"]["heading"] == "Inomhus"
    assert not chunks["afs-2023-12:kap1:2a§"]["text"].endswith(
        ("Temperatur", "Inomhus")
    )


def test_support_links_from_the_website_are_dropped():
    all_text = " ".join(c["text"] for c in parse_chunks("afs-2023-12", CHAPTERED))
    assert "Stöd och verktyg" not in all_text


def test_line_breaks_inside_a_paragraph_keep_words_apart():
    text = by_id(parse_chunks("afs-2023-12", CHAPTERED))["afs-2023-12:kap1:2a§"]["text"]
    assert "standarden\nSS-EN 1838:2013." in text


def test_unexpected_section_sign_fails_loudly():
    html = '<div class="rules"><span class="section-sign">§ 1</span><p>x</p></div>'
    with pytest.raises(ValueError, match="unexpected section sign"):
        parse_chunks("afs-2023-1", html)
