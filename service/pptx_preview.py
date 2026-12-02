"""Read slide text and bitmap references without extracting a PowerPoint package."""

import posixpath
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

MIB = 1024 * 1024
MAX_IMAGE_BYTES = 12 * MIB
MAX_IMAGES_PER_PAGE = 3
MAX_PAGES = 1000
MAX_PAGE_TEXT = 900
NO_PREVIEW_MESSAGE = "该页没有可提取的文字或位图，原件已留存。"
INDEX_XML_LIMIT = 4 * MIB
PAGE_XML_LIMIT = 32 * MIB

IMAGE_TYPES = {
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
    ".webp": "image/webp", ".gif": "image/gif",
}
DRAWING_NAMESPACES = {
    "http://schemas.openxmlformats.org/drawingml/2006/main",
    "http://purl.oclc.org/ooxml/drawingml/main",
}
RELATIONSHIP_NAMESPACES = {
    "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "http://purl.oclc.org/ooxml/officeDocument/relationships",
}


class PreviewError(ValueError):
    pass


def local_name(tag):
    return tag.rsplit("}", 1)[-1]


def relationship_id(node, name):
    return next((node.attrib[f"{{{ns}}}{name}"] for ns in RELATIONSHIP_NAMESPACES if f"{{{ns}}}{name}" in node.attrib), None)


def resolve_part(source, target):
    parsed = urlsplit(target)
    if parsed.scheme or parsed.netloc:
        return None
    path = unquote(parsed.path)
    if not path or "\\" in path:
        return None
    part = posixpath.normpath(path.lstrip("/") if path.startswith("/") else posixpath.join(posixpath.dirname(source), path))
    return None if part in (".", "..") or part.startswith("../") else part


def load_index(archive, name):
    info = archive.getinfo(name)
    if info.file_size > INDEX_XML_LIMIT:
        raise PreviewError("PPTX 的目录结构过大，无法读取页码。")
    with archive.open(info) as stream:
        return ElementTree.parse(stream).getroot()


def relationships(archive, source):
    folder, name = posixpath.split(source)
    relations_file = posixpath.join(folder, "_rels", name + ".rels")
    try:
        root = load_index(archive, relations_file)
    except KeyError:
        return {}
    return {
        link.get("Id"): resolve_part(source, link.get("Target", ""))
        for link in root
        if local_name(link.tag) == "Relationship" and link.get("TargetMode", "").lower() != "external"
    }


def text_and_images(archive, page_part):
    info = archive.getinfo(page_part)
    if info.file_size > PAGE_XML_LIMIT:
        return [], []
    paragraphs, runs, embeds = [], [], []
    remaining = MAX_PAGE_TEXT
    with archive.open(info) as stream:
        for _, node in ElementTree.iterparse(stream, events=("end",)):
            namespace, _, tag = node.tag.lstrip("{").rpartition("}")
            if namespace in DRAWING_NAMESPACES:
                if tag == "t" and node.text and remaining:
                    text = node.text[:remaining]
                    runs.append(text)
                    remaining -= len(text)
                elif tag == "p" and runs:
                    text = "".join(runs).strip()
                    if text:
                        paragraphs.append(text)
                    runs.clear()
                elif tag == "blip" and len(embeds) < MAX_IMAGES_PER_PAGE * 4:
                    embed = relationship_id(node, "embed")
                    if embed and embed not in embeds:
                        embeds.append(embed)
            node.clear()

    images = []
    if embeds:
        links = relationships(archive, page_part)
        for embed in embeds:
            part = links.get(embed)
            if not part or posixpath.splitext(part)[1].lower() not in IMAGE_TYPES:
                continue
            try:
                size = archive.getinfo(part).file_size
            except KeyError:
                continue
            if 0 < size <= MAX_IMAGE_BYTES:
                images.append(part)
                if len(images) == MAX_IMAGES_PER_PAGE:
                    break
    return paragraphs, images


def main_slide_nodes(root):
    namespace = root.tag[:root.tag.rfind("}") + 1]
    slide_list = root.find(f"{namespace}sldIdLst")
    return slide_list.findall(f"{namespace}sldId") if slide_list is not None else []


def legacy_slide_count(path, previous_count):
    """Identify previews where a trailing extension was counted as extra slides."""
    with ZipFile(path) as archive:
        root = load_index(archive, "ppt/presentation.xml")
    primary = main_slide_nodes(root)
    legacy = [node for node in root.iter() if local_name(node.tag) == "sldId"]
    if primary and len(primary) < previous_count == len(legacy) and primary == legacy[:len(primary)]:
        return len(primary)
    return None


def preview_pptx(path):
    presentation = "ppt/presentation.xml"
    try:
        with ZipFile(path) as archive:
            root = load_index(archive, presentation)
            links = relationships(archive, presentation)
            order = [relationship_id(node, "id") for node in main_slide_nodes(root)]
            if not order:
                raise PreviewError("PPTX 没有可读取的幻灯片。")
            if len(order) > MAX_PAGES:
                raise PreviewError(f"PPTX 超过 {MAX_PAGES} 页，请拆成多个章节。")
            slides, pictures = [], []
            for number, rel_id in enumerate(order, 1):
                page_part = links.get(rel_id)
                try:
                    text, images = text_and_images(archive, page_part) if page_part else ([], [])
                except (KeyError, ValueError, BadZipFile, RuntimeError, ElementTree.ParseError):
                    text, images = [], []
                if not text:
                    text = [f"第 {number} 页"]
                    if not images:
                        text.append(NO_PREVIEW_MESSAGE)
                slides.append(text)
                pictures.append(images)
            return slides, pictures
    except (KeyError, BadZipFile, RuntimeError, ElementTree.ParseError) as error:
        raise PreviewError("无法读取这个 PPTX，建议在 PowerPoint 或 WPS 中另存为 PPTX 后重传。") from error


def read_picture(path, part):
    mime = IMAGE_TYPES.get(posixpath.splitext(part)[1].lower())
    if mime is None:
        return None
    try:
        with ZipFile(path) as archive:
            info = archive.getinfo(part)
            if 0 < info.file_size <= MAX_IMAGE_BYTES:
                data = archive.read(info)
                signatures = {
                    "image/jpeg": data.startswith(b"\xff\xd8\xff"),
                    "image/png": data.startswith(b"\x89PNG\r\n\x1a\n"),
                    "image/gif": data[:6] in (b"GIF87a", b"GIF89a"),
                    "image/webp": data.startswith(b"RIFF") and data[8:12] == b"WEBP",
                }
                if signatures[mime]:
                    return data, mime
    except (OSError, KeyError, BadZipFile, RuntimeError):
        return None
    return None
