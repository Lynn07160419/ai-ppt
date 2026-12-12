#!/usr/bin/env python3
"""Read-only OOXML screening for classroom and presentation edits. Python 3.9+."""
import argparse
import collections
import hashlib
import json
import math
import posixpath
import re
import struct
import sys
import xml.etree.ElementTree as ET
from urllib.parse import unquote
from zipfile import ZipFile, BadZipFile

NS = '{*}'
FALSE = {'false', '0', 'off', 'no'}
TRUE = {'true', '1', 'on', 'yes'}


def xml(z, part):
    if z.getinfo(part).file_size > 64 * 1024 * 1024:
        raise ValueError(f'XML 部件过大，请改用专用工具检查 {part}')
    return ET.fromstring(z.read(part))


def ordered_slides(z):
    owner = 'ppt/presentation.xml'
    parts = {}
    for r in xml(z, 'ppt/_rels/presentation.xml.rels'):
        if r.get('Type', '').endswith('/slide') and r.get('TargetMode') != 'External':
            parts[r.get('Id')] = posixpath.normpath(posixpath.join('ppt', unquote(r.attrib['Target']))).lstrip('/')
    ids = xml(z, owner).find(NS+'sldIdLst')
    if ids is None:
        raise ValueError('缺少演示页顺序表')
    for n, entry in enumerate(ids.findall(NS+'sldId'), 1):
        key = next((v for k, v in entry.attrib.items() if k.endswith('}id')), None)
        if key not in parts:
            raise ValueError(f'第 {n} 页的幻灯片关系无效')
        yield n, parts[key]


def objects(parent):
    for el in parent:
        kind = el.tag.split('}')[-1]
        if kind not in ('sp', 'grpSp', 'graphicFrame', 'cxnSp'):
            continue
        item = el.find('./*/{*}cNvPr')
        if item is not None and item.get('hidden', '').lower() in TRUE:
            continue
        name = item.get('name', '') if item is not None else ''
        if kind == 'grpSp':
            yield from objects(el)
        elif kind == 'graphicFrame':
            for index, cell in enumerate(el.iterfind('.//{*}tc'), 1):
                body = cell.find(NS+'txBody')
                if body is not None:
                    yield f'{name} 单元格 {index}', 'table', body
        else:
            body = el.find(NS+'txBody')
            if body is None:
                continue
            ph = el.find('./*/{*}nvPr/{*}ph')
            role = ph.get('type', '') if ph is not None else ''
            label = re.sub(r'[\s_-]+', '', name.casefold())
            if role in ('title', 'ctrTitle') or re.fullmatch(r'(?:title|maintitle|标题|主标题)\d*', label):
                role = 'title'
            elif role in ('sldNum', 'dt', 'ftr', 'hdr') or re.fullmatch(r'(?:slidenumber|pagenumber|页码|幻灯片编号)\d*', label):
                role = 'folio'
            else:
                role = 'body'
            yield name or role, role, body


def run_styles(body, p):
    fmt = p.find(NS+'pPr')
    level = int(fmt.get('lvl', '0')) + 1 if fmt is not None else 1
    defaults = [p.find('{*}pPr/{*}defRPr'),
                body.find(f'{NS}lstStyle/{NS}lvl{level}pPr/{NS}defRPr'),
                body.find('{*}lstStyle/{*}defPPr/{*}defRPr')]
    shrink = body.find('{*}bodyPr/{*}normAutofit')
    scale = 1.0
    if shrink is not None:
        val = shrink.get('fontScale', '100000')
        scale = float(val[:-1])/100 if val.endswith('%') else float(val)/100000
    for run in p:
        t = run.findtext(NS+'t', '').strip()
        if not t:
            continue
        size, color = None, None
        for props in [run.find(NS+'rPr')] + defaults:
            if props is None:
                continue
            if size is None and props.get('sz'):
                size = int(props.get('sz')) / 100 * scale
            ink = props.find('{*}solidFill/*')
            if color is None and ink is not None and ink.get('val'):
                color = ink.get('val')
        yield t, size, color


def inspect_slide(page, root, minimum, previous):
    flags, fields = [], []
    def flag(code, where, sample):
        flags.append(dict(page=page, code=code, object=where, detail=sample[:95]))
    tree = root.find('{*}cSld/{*}spTree')
    if tree is None:
        raise ValueError(f'缺少第 {page} 页的形状树')
    for obj, role, body in objects(tree):
        paras = [(p, ''.join(t.text or '' for t in p.iterfind('.//{*}t')).strip())
                 for p in body.findall(NS+'p')]
        paras = [(p, t) for p, t in paras if t]
        if paras:
            fields.append((obj, role, body, paras))
    titles = [''.join(t for _, t in ps) for _, role, _, ps in fields if role == 'title']
    if len(titles) != 1:
        flag('核对标题', '整页', f'识别到 {len(titles)} 个标题，请看渲染图')
    title = ' '.join(titles)
    is_refs = re.search(r'参考文献|资料$|资料来源|引文|参考资料|references|sources|bibliography', title, re.I)
    if title and not re.search(r'[？?]', title) and re.search(r'^(怎样|怎么|为什么|为何|是否|谁来|如何)|[吗呢]$',title):
        flag('核对标题语气', '标题', title)
    seen, styles, colors = {}, collections.defaultdict(set), set()
    smallest, unknown = None, 0
    for name, role, body, paras in fields:
        for p, line in paras:
            if re.search(r'单击此处(?:添加|输入|编辑)|此处添加(?:标题|正文)|click (?:here )?to (?:add|edit)|lorem ipsum', line, re.I):
                flag('模板示例文字', name, line)
            if role == 'title' and re.search(r'[？?—]|--|(?<!\d)[:：]|[:：](?!\d)', line):
                flag('标题标点', name, line)
            if '·' in line and not is_refs:
                flag('核对间隔号', name, line)
            if role != 'title' and not is_refs and re.match(r'^(?:(?:数据|图片|资料|视频|信息|图表)?来源|出处|图源|source[s]?)(?:[\s:：]|$)', line, re.I):
                flag('核对来源条', name, line)
            if p.find(NS+'br') is not None:
                flag('段内硬换行', name, line)
            key = re.sub(r'\s+', '', line).rstrip('。，.!！')
            if len(key) >= 6 and role not in ('table', 'folio'):
                if key in seen:
                    flag('重复段落', f'{seen[key]} / {name}', line)
                seen[key] = name
            if role == 'body' and len(key) >= 18 and not is_refs:
                first = previous.setdefault(key, page)
                if first != page:
                    flag('跨页重复段落', name, f'与第 {first} 页相同 {line}')
            for txt, pt, color in run_styles(body, p):
                if pt is None:
                    unknown += len(txt)
                else:
                    smallest = min(pt, smallest) if smallest is not None else pt
                    if pt * 4 / 3 + 1e-8 < minimum:
                        flag('字号偏小', name, f'{pt:g} pt（{pt*4/3:.2f} px） {txt}')
                if role == 'body' and not is_refs and not re.fullmatch(r'\d{1,3}', line):
                    if pt is not None:
                        styles[pt].add(name)
                    if color:
                        colors.add(color)
    if unknown:
        flag('待核字号', '整页', f'有 {unknown} 个字符需要核对继承样式')
    # An untagged heading can look like body text. Review the heading first.
    if len(titles) == 1 and len(styles) > 1:
        flag('正文字号不一', '整页', '，'.join(f'{pt:g} pt 在 {"/".join(sorted(styles[pt]))}' for pt in sorted(styles)))
    if len(titles) == 1 and len(colors) > 1:
        flag('正文多色', '整页', '，'.join(sorted(colors)))
    return dict(page=page, title=title, min_known_pt=smallest,
                body_pt=sorted(styles), unresolved_chars=unknown), flags


def image_size(z, path):
    """Read PNG/JPEG dimensions without rasterizing the image."""
    with z.open(path) as fh:
        header = fh.read(24)
        if len(header) == 24 and header.startswith(b'\x89PNG\r\n\x1a\n'):
            return struct.unpack('>II', header[16:24])
        if not header.startswith(b'\xff\xd8'):
            return None
        fh.seek(2)
        while fh.tell() < 1048576 and fh.read(1) == b'\xff':
            tag = fh.read(1)
            while tag == b'\xff' and fh.tell() < 1048576:
                tag = fh.read(1)
            if not tag or tag[0] in (0xda, 0xd9, 0xff):
                return None
            length = int.from_bytes(fh.read(2), 'big')
            if length < 2:
                return None
            if 0xc0 <= tag[0] <= 0xcf and tag[0] not in (0xc4, 0xc8, 0xcc):
                frame = fh.read(5)
                if len(frame) == 5:
                    height, width = struct.unpack('>HH', frame[1:])
                    return width, height
                return None
            fh.read(length-2)


def media_check(z, part, root, n, flags):
    folder, name = posixpath.split(part)
    rels_path = posixpath.join(folder, '_rels', name+'.rels')
    all_parts = set(z.namelist())
    rels = {} if rels_path not in all_parts else {r.get('Id'): r for r in xml(z, rels_path)}
    compared = 0
    def flag(code, obj, detail):
        flags.append(dict(page=n, code=code, object=obj, detail=detail[:95]))
    def local(r):
        return posixpath.normpath(posixpath.join(folder, unquote(r.attrib['Target']))).lstrip('/')
    missing = set()
    for rel in rels.values():
        kind = rel.get('Type', '').rsplit('/', 1)[-1]
        if kind not in ('video', 'audio', 'image', 'media'):
            continue
        if rel.get('TargetMode') == 'External':
            flag('核对外链媒体', kind, '检查放映设备的访问条件')
        elif local(rel) not in all_parts:
            missing.add(local(rel))
    for path in sorted(missing):
        flag('媒体缺失', '整页', path)
    for pic in root.findall('{*}cSld/{*}spTree/{*}pic'):
        blip = pic.find('{*}blipFill/{*}blip')
        item = pic.find('./*/{*}cNvPr')
        if item is not None and item.get('hidden', '').lower() in TRUE:
            continue
        obj = (item.get('name') if item is not None else None) or '图片'
        ext = pic.find('{*}spPr/{*}xfrm/{*}ext')
        if ext is None or blip is None or pic.find('{*}blipFill/{*}tile') is not None:
            continue
        key = next((v for k, v in blip.attrib.items() if k.endswith('}embed')), None)
        if not key:
            continue
        if key not in rels:
            flag('图片关系缺失', obj, key)
            continue
        r = rels[key]
        if r.get('TargetMode') == 'External' or local(r) in missing:
            continue
        fill = pic.find('{*}blipFill/{*}stretch/{*}fillRect')
        if fill is not None and any(v not in ('0','0%') for v in fill.attrib.values()):
            continue
        size = image_size(z, local(r))
        if not size:
            continue
        roi = pic.find('{*}blipFill/{*}srcRect')
        def portion(side):
            raw = '0' if roi is None else roi.get(side, '0')
            return float(raw[:-1])/100 if raw.endswith('%') else float(raw)/100000
        width, height = size
        width *= 1-portion('l')-portion('r')
        height *= 1-portion('t')-portion('b')
        dx, dy = int(ext.get('cx', '0')), int(ext.get('cy', '0'))
        if min(width, height, dx, dy) <= 0:
            flag('核对图片裁切', obj, '图片或裁切区域尺寸异常')
            continue
        compared += 1
        if abs(math.log((dx/dy)/(width/height))) > math.log(1.03):
            flag('核对图片比例', obj, f'裁切后 {width/height:.2f}，显示框 {dx/dy:.2f}')
    return compared


def package_hashes(z):
    parts = {}
    for info in z.infolist():
        if info.is_dir():
            continue
        if info.filename in parts:
            raise ValueError(f'存在重名部件 {info.filename}')
        digest = hashlib.sha256()
        with z.open(info) as f:
            for block in iter(lambda: f.read(1024*1024), b''):
                digest.update(block)
        parts[info.filename] = digest.hexdigest()
    return parts


def compare(before, after):
    with ZipFile(before) as base:
        old = package_hashes(base)
    new = package_hashes(after)
    changed_notes, other = [], []
    for part in sorted(old.keys() | new.keys()):
        if old.get(part) == new.get(part):
            continue
        if part in old and part in new and re.fullmatch(r'ppt/notesSlides/notesSlide\d+\.xml', part):
            changed_notes.append(part)
        else:
            other.append(part)
    return dict(changed_notes=changed_notes, other_changes=other)


def main():
    ap = argparse.ArgumentParser(description='只读检查 PPTX，列出需要人工核对的页和对象。')
    ap.add_argument('file', help='待检查的 PPTX')
    ap.add_argument('--min-px', type=float, default=15.0, help='最低可见字号，单位为 px')
    ap.add_argument('--notes-only', metavar='ORIGINAL', help='与原稿比较，检查是否只改了已有备注页')
    ap.add_argument('--json', action='store_true', help='输出结构化结果')
    args = ap.parse_args()
    if not math.isfinite(args.min_px) or args.min_px <= 0:
        ap.error('最低字号必须是有限正数')
    pages, hidden, findings, previous = [], [], [], {}
    try:
        with ZipFile(args.file) as z:
            for n, part in ordered_slides(z):
                root = xml(z, part)
                if root.get('show', '1').lower() in FALSE:
                    hidden.append(n)
                    continue
                info, flags = inspect_slide(n, root, args.min_px, previous)
                info['pictures_compared'] = media_check(z, part, root, n, flags)
                pages.append(info)
                findings.extend(flags)
            delta = compare(args.notes_only, z) if args.notes_only else None
    except (OSError, BadZipFile, KeyError, ValueError, ET.ParseError, RuntimeError) as e:
        ap.error(f'无法完成检查 {e}')
    if args.json:
        print(json.dumps(dict(pages=pages, hidden=hidden, min_px=args.min_px,
                              findings=findings, comparison=delta), ensure_ascii=False, indent=2))
    else:
        pics = sum(page['pictures_compared'] for page in pages)
        print(f'可见 {len(pages)} 页，跳过隐藏页 {len(hidden)} 页，核对 {pics} 幅图片比例，待复核 {len(findings)} 项。')
        for f in findings:
            print(f"第 {f['page']} 页 [{f['code']}] {f['object']}  {f['detail']}")
        if delta:
            print(f"已有备注页变化 {len(delta['changed_notes'])} 个，其他部件变化 {len(delta['other_changes'])} 个。")
            for part in delta['other_changes']:
                print('  '+part)
        print('仍需实看渲染图，核对讲述顺序、实际字号、图表、段距、图片和版面。')
    return int(bool(delta and delta['other_changes']))


if __name__ == '__main__':
    sys.exit(main())
