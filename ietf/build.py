"""Build the local review files. No publication or submission step."""

import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
SOURCES = {
    "core": HERE / "draft-borror-nntp3-01.md",
    "native": HERE / "draft-borror-nntp3-native-00.md",
    "federation": HERE / "draft-borror-nntp3-federation-01.md",
}
BUILD = HERE / "build"
CACHE = BUILD / "bib"


def render(source):
    """Resolve the companions' unpublished core reference from this checkout."""
    xml = subprocess.check_output(["mmark", source])
    if source == SOURCES["core"]:
        return xml
    core = ET.fromstring(render(SOURCES["core"]))
    name = core.attrib["docName"]
    include = (f'<xi:include href="https://bib.ietf.org/public/rfc/bibxml3/'
               f'reference.I-D.{name}.xml"/>').encode()
    if xml.count(include) != 1:
        raise ValueError(f"{source.name} must reference {name}")
    ref = ET.Element("reference", anchor="I-D.borror-nntp3")
    front = ET.SubElement(ref, "front")
    ET.SubElement(front, "title").text = core.findtext("./front/title")
    for author in core.findall("./front/author"):
        ET.SubElement(front, "author", fullname=author.attrib["fullname"])
    front.append(core.find("./front/date"))
    ET.SubElement(ref, "seriesInfo", name="Internet-Draft", value=name)
    return xml.replace(include, ET.tostring(ref))


def prepare(expanded, output):
    # Reserializing also drops the obsolete rfc2629-xhtml DTD from --expand.
    doc = ET.parse(expanded)
    root = doc.getroot()
    if root.get("docName") != output.stem:
        raise ValueError("The document name and Markdown filename must match")

    for block in root.findall(".//sourcecode[@type='json']"):
        if not isinstance(json.loads(block.text), dict):
            raise ValueError("Each standalone JSON example must be an object")

    # Mmark duplicates submissionType and category on seriesInfo.
    for series in root.findall("./front/seriesInfo"):
        for attr in ("stream", "status"):
            series.attrib.pop(attr, None)

    # Mmark creates placeholders even for an individual author.
    for parent in root.findall("./front") + root.findall("./front/author"):
        for child in list(parent):
            if child.tag in {"workgroup", "organization"} and not child.text:
                parent.remove(child)
    for address in root.findall("./front/author/address"):
        postal = address.find("postal")
        if postal is not None and not "".join(postal.itertext()).strip():
            address.remove(postal)

    for element in root.iter():
        if element.tag == "{http://www.w3.org/2001/XInclude}include":
            raise ValueError("Unresolved bibliography entry")
        # xml2rfc can put local cache paths into xml:base during expansion.
        element.attrib.pop("{http://www.w3.org/XML/1998/namespace}base", None)
    for front in root.findall(".//reference/front"):
        for abstract in front.findall("abstract"):
            front.remove(abstract)
    doc.write(output, encoding="utf-8", xml_declaration=True)


def check(path, mode):
    run = subprocess.run(["idnits", "--offline", "--mode", mode, "--fail-on",
                          "warnings", "--output", "json", path],
                         stdout=subprocess.PIPE, text=True)
    report = json.loads(run.stdout)
    counts = report["nitsBySeverity"]
    print(f"{path.name} ({mode}): {counts['error']} errors, {counts['warning']} warnings")
    for nit in report["nits"]:
        print(f"  {nit['code']}: {nit['desc']}")
    # Each companion depends on the core I-D. Keep that publication
    # warning visible. The submission checks and every other warning stay strict.
    companions = {SOURCES["federation"].stem, SOURCES["native"].stem}
    if (path.stem in companions and mode == "normal"
            and run.returncode == 2 and counts["error"] == 0 and counts["warning"] == 1
            and any(n["code"] == "NORMATIVE_REFERENCE_TO_DRAFT"
                    and SOURCES["core"].stem + "." in n["desc"] for n in report["nits"])):
        return
    run.check_returncode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true",
                        help="use previously cached IETF bibliography entries")
    parser.add_argument("--check", action="store_true",
                        help="run normal and submission checks offline on XML and text")
    parser.add_argument("--draft", choices=SOURCES, default="core",
                        help="select the document to build (default: core)")
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    source = SOURCES[args.draft]
    with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
        work = Path(tmp)
        raw = work / "source.xml"
        expanded = work / "expanded.xml"
        xml = work / (source.stem + ".xml")
        raw.write_bytes(render(source))
        formatter = ["xml2rfc", "--cache", CACHE]
        flags = ["--no-network"] if args.offline else []
        subprocess.run([*formatter, *flags, "--expand", raw, "-o", expanded], check=True)
        prepare(expanded, xml)
        subprocess.run([*formatter, "--no-network", "--no-rfc-local",
                        "--text", "--html", xml], check=True)
        if args.check:
            for path in (xml, xml.with_suffix(".txt")):
                for mode in ("normal", "submission"):
                    check(path, mode)
        for suffix in (".xml", ".txt", ".html"):
            path = xml.with_suffix(suffix)
            print(path.replace(BUILD / path.name))


if __name__ == "__main__":
    main()
