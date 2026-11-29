#!/usr/bin/env python3
"""Prepare narrow, fail-closed DEX edits for the pinned SMARTED APK.

This does not publish or sign an APK. It cannot establish ART/device behavior;
Android runtime verification and a signed APK comparison remain mandatory.
"""
import hashlib
import struct
import zlib

from androguard.core.dex import DEX
from loguru import logger

logger.remove()
PROVIDER = 'Lcom/google/android/gms/ads/MobileAdsInitProvider;'
SMART = 'Lsmartedtv/full/SmartAds;'
APP = 'Lsmartedtv/full/AppOpenActivity;'
PREROLL = 'Lsmartedtv/full/PreRollActivity;'
SUPER = 'Landroid/content/ContentProvider;'


def patch_dex(raw, dex_name):
    data = bytearray(raw)
    if data[:4] != b'dex\n' or hashlib.sha1(data[32:]).digest() != data[12:32]:
        raise ValueError('invalid DEX magic or SHA-1')
    if zlib.adler32(data[12:]) & 0xffffffff != struct.unpack_from('<I', data, 8)[0]:
        raise ValueError('invalid DEX Adler-32')
    targets = {
        'classes.dex': {(PROVIDER, 'attachInfo', '(Landroid/content/Context;Landroid/content/pm/ProviderInfo;)V'): 'super'},
        'classes4.dex': {(SMART, 'init', '(Landroid/content/Context;)V'): 'void',
                         (SMART, 'adsPermitidos', '(Landroid/content/Context;)Z'): 'false',
                         (APP, 'carregar', '()V'): 'void_after_invoke',
                         (PREROLL, 'carregar', '()V'): 'void_after_invoke'},
    }
    wanted = targets.get(dex_name)
    if not wanted:
        raise ValueError('DEX is not in the native ad allowlist')
    dex = DEX(raw)
    method_ids = dex.get_methods()
    matches = [i for i, item in enumerate(method_ids)
               if item.get_class_name() == SUPER and item.get_name() == 'attachInfo'
               and item.get_descriptor().replace(' ', '') == '(Landroid/content/Context;Landroid/content/pm/ProviderInfo;)V']
    if dex_name == 'classes.dex' and len(matches) != 1:
        raise ValueError('Android ContentProvider.attachInfo reference not unique')
    offsets = []
    found = set()
    for cls in dex.get_classes():
        for method in cls.get_methods():
            key = (cls.get_name(), method.get_name(), method.get_descriptor().replace(' ', ''))
            if key not in wanted:
                continue
            if key in found:
                raise ValueError('duplicate target native method')
            found.add(key)
            code = method.get_code()
            if not code:
                raise ValueError('target lacks code')
            insns = list(code.get_bc().get_instructions())
            off = code.get_off() + 16  # code_item header size
            if off + code.get_insns_size() * 2 > len(data):
                raise ValueError('DEX code out of range')
            mode = wanted[key]
            if mode == 'super':
                if (code.get_registers_size(), code.get_ins_size(), code.get_tries_size()) != (4, 3, 0):
                    raise ValueError('unexpected provider registers or exception handlers')
                if [i.get_name() for i in insns[:4]] != ['nop', 'iget-object', 'invoke-virtual', 'return-void']:
                    raise ValueError('unexpected provider implementation')
                # invoke-super {v1,v2,v3}, ContentProvider.attachInfo; return-void.
                patch = bytes([0x6f, 0x30]) + struct.pack('<H', matches[0]) + bytes([0x21, 0x03, 0x0e, 0x00])
                patch += b'\x00' * (code.get_insns_size() * 2 - len(patch))
            elif mode == 'void':
                if insns[0].get_name() != 'const-class' or insns[0].get_length() != 4:
                    raise ValueError('unexpected SmartAds.init entry')
                patch = b'\x0e\x00\x00\x00'  # return-void, aligned nop
            elif mode == 'false':
                if insns[0].get_name() != 'sget-boolean' or insns[0].get_length() != 4 or code.get_registers_size() < 1:
                    raise ValueError('unexpected adsPermitidos entry')
                patch = b'\x12\x00\x0f\x00'  # const/4 v0,0; return v0
            else:
                if len(insns) < 2 or [i.get_name() for i in insns[:2]] != ['invoke-static', 'move-result-object']:
                    raise ValueError('unexpected native load entry')
                if code.get_tries_size() != 0 or sum(i.get_length() for i in insns[:2]) != 8:
                    raise ValueError('unexpected native load code shape')
                patch = b'\x0e\x00' + b'\x00' * 6  # return-void, then nops
            if len(patch) > code.get_insns_size() * 2:
                raise ValueError('patch exceeds method body')
            data[off:off + len(patch)] = patch
            offsets.append({'class': key[0], 'method': key[1], 'offset': off, 'bytes': len(patch), 'kind': mode})
    if found != set(wanted):
        raise ValueError('native ad targets missing: ' + str(sorted(set(wanted) - found)))
    data[12:32] = hashlib.sha1(data[32:]).digest()
    struct.pack_into('<I', data, 8, zlib.adler32(data[12:]) & 0xffffffff)
    # No changes except exact code spans and the mandatory DEX checksums.
    permitted = set(range(8, 32))
    for item in offsets:
        permitted.update(range(item['offset'], item['offset'] + item['bytes']))
    if any(a != b and i not in permitted for i, (a, b) in enumerate(zip(raw, data))):
        raise ValueError('DEX modified outside allowed code spans')
    DEX(bytes(data))  # Structural parse; this is not Android ART verification.
    return bytes(data), offsets
