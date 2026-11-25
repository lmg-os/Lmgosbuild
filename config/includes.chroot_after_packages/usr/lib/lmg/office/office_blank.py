"""Empty project files in public formats, written by hand so a new project needs no LibreOffice run: .docx .xlsx .pptx (OOXML) and .odg .odf (ODF)."""
import io, zipfile

CT = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
def rels(items): return CT + '<Relationships xmlns="%s">%s</Relationships>' % (PKG, "".join('<Relationship Id="%s" Type="%s/%s" Target="%s"/>' % i for i in items))
def types(overrides, defaults=()):
    d = '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
    return CT + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">%s%s</Types>' % (d, "".join('<Override PartName="%s" ContentType="application/vnd.openxmlformats-officedocument.%s+xml"/>' % o for o in overrides))
def zipped(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in files: z.writestr(k, v)
    return b.getvalue()

def docx(rtl=False):
    W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    ppr = "<w:pPr><w:bidi/></w:pPr>" if rtl else ""
    sect = '<w:sectPr>%s<w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="708" w:footer="708" w:gutter="0"/>%s</w:sectPr>' % ("", "<w:bidi/>" if rtl else "")
    doc = CT + '<w:document xmlns:w="%s"><w:body><w:p>%s</w:p>%s</w:body></w:document>' % (W, ppr, sect)
    sty = (CT + '<w:styles xmlns:w="%s"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="Noto Sans CJK SC" w:cs="Vazirmatn"/>'
           '<w:sz w:val="22"/><w:szCs w:val="22"/><w:lang w:val="en-US" w:eastAsia="zh-CN" w:bidi="fa-IR"/></w:rPr></w:rPrDefault>'
           '<w:pPrDefault><w:pPr><w:spacing w:after="160" w:line="259" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
           '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style></w:styles>') % W
    return zipped([("[Content_Types].xml", types([("/word/document.xml", "wordprocessingml.document.main"), ("/word/styles.xml", "wordprocessingml.styles")])),
                   ("_rels/.rels", rels([("rId1", REL, "officeDocument", "word/document.xml")]).replace(REL + "/officeDocument", REL + "/officeDocument")),
                   ("word/document.xml", doc), ("word/styles.xml", sty),
                   ("word/_rels/document.xml.rels", rels([("rId1", REL, "styles", "styles.xml")]))])

def xlsx(rtl=False):
    M = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    sheet = CT + '<worksheet xmlns="%s"><sheetViews><sheetView workbookViewId="0"%s/></sheetViews><sheetFormatPr defaultRowHeight="15"/><sheetData/></worksheet>' % (M, ' rightToLeft="1"' if rtl else "")
    wb = CT + '<workbook xmlns="%s" xmlns:r="%s"><sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>' % (M, REL)
    sty = (CT + '<styleSheet xmlns="%s"><fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts><fills count="2"><fill><patternFill patternType="none"/></fill>'
           '<fill><patternFill patternType="gray125"/></fill></fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
           '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/></cellXfs>'
           '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>') % M
    return zipped([("[Content_Types].xml", types([("/xl/workbook.xml", "spreadsheetml.sheet.main"), ("/xl/worksheets/sheet1.xml", "spreadsheetml.worksheet"), ("/xl/styles.xml", "spreadsheetml.styles")])),
                   ("_rels/.rels", rels([("rId1", REL, "officeDocument", "xl/workbook.xml")])), ("xl/workbook.xml", wb), ("xl/worksheets/sheet1.xml", sheet), ("xl/styles.xml", sty),
                   ("xl/_rels/workbook.xml.rels", rels([("rId1", REL, "worksheet", "worksheets/sheet1.xml"), ("rId2", REL, "styles", "styles.xml")]))])

NSP = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="%s" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"' % REL
GRP = ('<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>')
def ph(i, name, typ, x, y, cx, cy, text="", idx=None, anchor=""):
    return ('<p:sp><p:nvSpPr><p:cNvPr id="%d" name="%s"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph type="%s"%s/></p:nvPr></p:nvSpPr><p:spPr>%s</p:spPr>'
            '<p:txBody><a:bodyPr%s/><a:lstStyle/><a:p>%s<a:endParaRPr lang="en-US"/></a:p></p:txBody></p:sp>') % (
        i, name, typ, (' idx="%d"' % idx) if idx else "", ('<a:xfrm><a:off x="%d" y="%d"/><a:ext cx="%d" cy="%d"/></a:xfrm>' % (x, y, cx, cy)) if cx else "", anchor,
        ('<a:r><a:rPr lang="en-US"/><a:t>%s</a:t></a:r>' % text) if text else "")
THEME = (CT + '<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="Minesword"><a:themeElements><a:clrScheme name="Minesword"><a:dk1><a:srgbClr val="1F2937"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1>'
         '<a:dk2><a:srgbClr val="0F172A"/></a:dk2><a:lt2><a:srgbClr val="F1F5F9"/></a:lt2><a:accent1><a:srgbClr val="2563EB"/></a:accent1><a:accent2><a:srgbClr val="14B8A6"/></a:accent2>'
         '<a:accent3><a:srgbClr val="F97316"/></a:accent3><a:accent4><a:srgbClr val="A855F7"/></a:accent4><a:accent5><a:srgbClr val="22C55E"/></a:accent5><a:accent6><a:srgbClr val="EC4899"/></a:accent6>'
         '<a:hlink><a:srgbClr val="2563EB"/></a:hlink><a:folHlink><a:srgbClr val="7C3AED"/></a:folHlink></a:clrScheme>'
         '<a:fontScheme name="Minesword"><a:majorFont><a:latin typeface="Calibri"/><a:ea typeface=""/><a:cs typeface="Vazirmatn"/></a:majorFont><a:minorFont><a:latin typeface="Calibri"/><a:ea typeface=""/><a:cs typeface="Vazirmatn"/></a:minorFont></a:fontScheme>'
         '<a:fmtScheme name="Minesword"><a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst>'
         '<a:lnStyleLst><a:ln w="6350"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="12700"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="19050"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst>'
         '<a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>'
         '<a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>')

def pptx(rtl=False):
    P = "http://schemas.openxmlformats.org/presentationml/2006/main"
    pres = (CT + '<p:presentation %s><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst><p:sldIdLst><p:sldId id="256" r:id="rId2"/></p:sldIdLst>'
            '<p:sldSz cx="12192000" cy="6858000"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>') % NSP
    lvl = lambda sz: '<a:lvl1pPr><a:defRPr sz="%d"/></a:lvl1pPr>' % sz
    master = (CT + '<p:sldMaster %s><p:cSld><p:bg><p:bgRef idx="1001"><a:schemeClr val="bg1"/></p:bgRef></p:bg><p:spTree>%s%s%s</p:spTree></p:cSld>'
              '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
              '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst><p:txStyles><p:titleStyle>%s</p:titleStyle><p:bodyStyle>%s</p:bodyStyle><p:otherStyle>%s</p:otherStyle></p:txStyles></p:sldMaster>') % (
        NSP, GRP, ph(2, "Title", "title", 838200, 365125, 10515600, 1325563, "Click to edit the title"), ph(3, "Text", "body", 838200, 1825625, 10515600, 4351338, "Click to edit the text", idx=1), lvl(4400), lvl(2800), lvl(1800))
    layout = (CT + '<p:sldLayout %s type="title" preserve="1"><p:cSld name="Title Slide"><p:spTree>%s%s%s</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>') % (
        NSP, GRP, ph(2, "Title", "ctrTitle", 1524000, 1122363, 9144000, 2387600, "Click to add a title", anchor=' anchor="b"'), ph(3, "Subtitle", "subTitle", 1524000, 3602038, 9144000, 1655762, "Click to add a subtitle", idx=1))
    slide = (CT + '<p:sld %s><p:cSld><p:spTree>%s%s%s</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>') % (NSP, GRP, ph(2, "Title", "ctrTitle", 0, 0, 0, 0), ph(3, "Subtitle", "subTitle", 0, 0, 0, 0, idx=1))
    o = lambda name, ct: ("/ppt/" + name, ct)
    return zipped([("[Content_Types].xml", types([o("presentation.xml", "presentationml.presentation.main"), o("slideMasters/slideMaster1.xml", "presentationml.slideMaster"),
                                                  o("slideLayouts/slideLayout1.xml", "presentationml.slideLayout"), o("slides/slide1.xml", "presentationml.slide"), o("theme/theme1.xml", "theme")])),
                   ("_rels/.rels", rels([("rId1", REL, "officeDocument", "ppt/presentation.xml")])), ("ppt/presentation.xml", pres),
                   ("ppt/_rels/presentation.xml.rels", rels([("rId1", REL, "slideMaster", "slideMasters/slideMaster1.xml"), ("rId2", REL, "slide", "slides/slide1.xml"), ("rId3", REL, "theme", "theme/theme1.xml")])),
                   ("ppt/slideMasters/slideMaster1.xml", master), ("ppt/slideMasters/_rels/slideMaster1.xml.rels", rels([("rId1", REL, "slideLayout", "../slideLayouts/slideLayout1.xml"), ("rId2", REL, "theme", "../theme/theme1.xml")])),
                   ("ppt/slideLayouts/slideLayout1.xml", layout), ("ppt/slideLayouts/_rels/slideLayout1.xml.rels", rels([("rId1", REL, "slideMaster", "../slideMasters/slideMaster1.xml")])),
                   ("ppt/slides/slide1.xml", slide), ("ppt/slides/_rels/slide1.xml.rels", rels([("rId1", REL, "slideLayout", "../slideLayouts/slideLayout1.xml")])), ("ppt/theme/theme1.xml", THEME)])

ODF_NS = ('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" '
          'xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" office:version="1.2"')
def _odf(mime, content, styles):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), mime)
        z.writestr("META-INF/manifest.xml", '<?xml version="1.0" encoding="UTF-8"?><manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2">'
                   '<manifest:file-entry manifest:full-path="/" manifest:media-type="%s"/><manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>'
                   '<manifest:file-entry manifest:full-path="styles.xml" manifest:media-type="text/xml"/></manifest:manifest>' % mime, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("content.xml", content, compress_type=zipfile.ZIP_DEFLATED); z.writestr("styles.xml", styles, compress_type=zipfile.ZIP_DEFLATED)
    return b.getvalue()

def odg(rtl=False):
    st = ('<?xml version="1.0" encoding="UTF-8"?><office:document-styles %s><office:automatic-styles><style:page-layout style:name="PM1"><style:page-layout-properties fo:page-width="29.7cm" fo:page-height="21cm" '
          'fo:margin-top="1cm" fo:margin-bottom="1cm" fo:margin-left="1cm" fo:margin-right="1cm"/></style:page-layout></office:automatic-styles><office:master-styles><style:master-page style:name="Default" style:page-layout-name="PM1"/></office:master-styles></office:document-styles>') % ODF_NS
    ct = '<?xml version="1.0" encoding="UTF-8"?><office:document-content %s><office:body><office:drawing><draw:page draw:name="Page 1" draw:master-page-name="Default"/></office:drawing></office:body></office:document-content>' % ODF_NS
    return _odf("application/vnd.oasis.opendocument.graphics", ct, st)

def odf(rtl=False):
    m = '<?xml version="1.0" encoding="UTF-8"?><math xmlns="http://www.w3.org/1998/Math/MathML"><semantics><mrow/><annotation encoding="StarMath 5.0"></annotation></semantics></math>'
    return _odf("application/vnd.oasis.opendocument.formula", m, '<?xml version="1.0" encoding="UTF-8"?><office:document-styles %s/>' % ODF_NS)

BUILDERS = {"doc": docx, "sheet": xlsx, "slide": pptx, "draw": odg, "math": odf}
