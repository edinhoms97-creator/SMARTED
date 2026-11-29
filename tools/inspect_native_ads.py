#!/usr/bin/env python3
"""Read-only DEX class/method inventory for ad-specific native entry points.

Only class and method names/return descriptors are reported; strings and other
application data are not emitted. Not a complete call-graph or runtime audit.
"""
import argparse
import json
import struct
import zipfile


def uleb(data, offset):
    value = 0
    for shift in range(0, 35, 7):
        byte = data[offset]
        offset += 1
        value |= (byte & 127) << shift
        if not byte & 128:
            return value, offset
    raise ValueError('invalid DEX uleb128')


def class_inventory(data):
    if not data.startswith(b'dex\n') or len(data) < 112:
        raise ValueError('unsupported DEX')
    def u32(off): return struct.unpack_from('<I', data, off)[0]
    strings_count, strings_off = u32(56), u32(60)
    types_count, types_off = u32(64), u32(68)
    proto_count, proto_off = u32(72), u32(76)
    methods_count, methods_off = u32(88), u32(92)
    classes_count, classes_off = u32(96), u32(100)
    def string(i):
        if i >= strings_count: raise ValueError('invalid string index')
        start = u32(strings_off + 4 * i)
        _, start = uleb(data, start)
        end = data.index(b'\0', start)
        return data[start:end].decode('utf-8', 'replace')
    def typ(i):
        if i >= types_count: raise ValueError('invalid type index')
        return string(u32(types_off + 4 * i))
    def method(i):
        if i >= methods_count: raise ValueError('invalid method index')
        class_idx, proto_idx, name_idx = struct.unpack_from('<HHI', data, methods_off + 8 * i)
        if proto_idx >= proto_count: raise ValueError('invalid proto index')
        result_type = u32(proto_off + 12 * proto_idx + 4)
        return typ(class_idx), string(name_idx), typ(result_type)
    result = []
    for i in range(classes_count):
        pos = classes_off + 32 * i
        desc = typ(u32(pos))
        low = desc.lower()
        is_provider = desc == 'Lcom/google/android/gms/ads/MobileAdsInitProvider;'
        is_app_ads = 'google/' not in low and any(x in low for x in ('smartads', 'admob', 'smartad'))
        if not (is_provider or is_app_ads): continue
        class_data = u32(pos + 24)
        methods = []
        if class_data:
            counts = []
            for _ in range(4):
                val, class_data = uleb(data, class_data)
                counts.append(val)
            for _ in range(counts[0] + counts[1]):
                _, class_data = uleb(data, class_data)
                _, class_data = uleb(data, class_data)
            for num in counts[2:]:
                index = 0
                for _ in range(num):
                    diff, class_data = uleb(data, class_data)
                    _, class_data = uleb(data, class_data)
                    code_off, class_data = uleb(data, class_data)
                    index += diff
                    owner, name, return_type = method(index)
                    if owner != desc: raise ValueError('method class mismatch')
                    methods.append({'name': name, 'returns': return_type,
                                    'has_code': code_off != 0})
        result.append({'class': desc, 'methods': methods})
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('apk')
    parser.add_argument('--calls', action='store_true')
    parser.add_argument('--focus', action='store_true')
    args = parser.parse_args()
    if args.focus:
        from androguard.core.dex import DEX
        from loguru import logger
        logger.remove()
        targets = {
            'Lcom/google/android/gms/ads/MobileAdsInitProvider;': {'<init>', 'onCreate', 'attachInfo'},
            'Lcom/google/android/gms/ads/internal/client/zzek;': {'<init>', 'onCreate', 'attachInfo'},
            'Lsmartedtv/full/SmartAds;': {'init', 'adsPermitidos'},
            'Lsmartedtv/full/AppOpenActivity;': {'carregar'},
            'Lsmartedtv/full/PreRollActivity;': {'carregar'},
        }
        result = []
        with zipfile.ZipFile(args.apk) as z:
            for name in z.namelist():
                if not (name.startswith('classes') and name.endswith('.dex') and '/' not in name):
                    continue
                dex = DEX(z.read(name))
                for cls in dex.get_classes():
                    owner = cls.get_name()
                    if owner not in targets:
                        continue
                    for method in cls.get_methods():
                        if method.get_name() not in targets[owner] or not method.get_code():
                            continue
                        code = method.get_code()
                        instr = list(code.get_bc().get_instructions())
                        calls = [x.get_output().split(', ')[-1] for x in instr if x.get_name().startswith('invoke-')]
                        result.append({'dex': name, 'class': owner, 'method': method.get_name(),
                                       'descriptor': method.get_descriptor(), 'registers': code.get_registers_size(),
                                       'tries': code.get_tries_size(), 'ins': code.get_ins_size(), 'first': [[x.get_name(), x.get_length()] for x in instr[:4]],
                                       'calls': calls})
        for item in result:
            print('::notice title=Native focus::' + json.dumps(item, ensure_ascii=True).replace('%', '%25'))
        return
    if args.calls:
        from androguard.core.dex import DEX
        from loguru import logger
        logger.remove()
        calls = []
        with zipfile.ZipFile(args.apk) as z:
            for name in z.namelist():
                if not (name.startswith('classes') and name.endswith('.dex') and '/' not in name):
                    continue
                dex = DEX(z.read(name))
                for cls in dex.get_classes():
                    owner = cls.get_name()
                    if not owner.startswith(('Lsmartedtv/', 'Lorg/xbmc/')):
                        continue
                    for method in cls.get_methods():
                        code = method.get_code()
                        if not code:
                            continue
                        for insn in code.get_bc().get_instructions():
                            if insn.get_name().startswith('invoke-'):
                                called = insn.get_output()
                                target = called.split(', ')[-1]
                                if target.startswith('Lcom/google/android/gms/ads/') and any(x in target for x in (';->initialize(', ';->load(', ';->show(')):
                                    calls.append([owner, method.get_name(), target])
        print('::notice title=App native AdMob calls::' + json.dumps(calls, ensure_ascii=True))
        return
    result = {}
    with zipfile.ZipFile(args.apk) as z:
        for name in z.namelist():
            if name.startswith('classes') and name.endswith('.dex') and '/' not in name:
                findings = class_inventory(z.read(name))
                if findings: result[name] = findings
    text = json.dumps(result, ensure_ascii=True)
    for i in range(0, len(text), 6000):
        print('::notice title=Native ad DEX::' + text[i:i+6000].replace('%', '%25'))


if __name__ == '__main__':
    main()
