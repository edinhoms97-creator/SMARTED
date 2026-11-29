#!/usr/bin/env python3
"""Summarize observable DNS/TLS-SNI/HTTP host categories in emulator PCAP.

This captures the entire emulator, not an Android UID. Incomplete TCP streams,
TLS ECH, QUIC, DoH and IP-only flows are deliberately not classified. It cannot
prove a negative, attribute requests or confirm HTTP responses/tracking.
"""
from collections import Counter
import json
from pathlib import Path
import struct
import sys
import dpkt


def category(host):
    host = host.lower().rstrip('.')
    if host == 'vast.yomeno.xyz':
        return 'vast_host'
    domains = ('doubleclick.net', 'googlesyndication.com', 'googleadservices.com',
               'admob.com', 'adservice.google.com', 'googleads.g.doubleclick.net')
    if any(host == d or host.endswith('.' + d) for d in domains):
        return 'google_ads_host'
    return None


def sni(payload):
    try:
        records, _ = dpkt.ssl.tls_multi_factory(payload)
        for record in records:
            if record.type != 22:
                continue
            handshake = dpkt.ssl.TLSHandshake(record.data)
            if handshake.type != 1:
                continue
            hello = handshake.data
            for kind, data in hello.extensions:
                if kind != 0 or len(data) < 5:
                    continue
                total = struct.unpack('>H', data[:2])[0]
                if total + 2 > len(data) or data[2] != 0:
                    continue
                length = struct.unpack('>H', data[3:5])[0]
                return data[5:5 + length].decode('ascii')
    except (ValueError, UnicodeError, dpkt.NeedData, dpkt.UnpackError, AttributeError):
        pass
    return None


def summarize(path):
    counts = Counter()
    with open(path, 'rb') as src:
        reader = dpkt.pcap.Reader(src)
        counts['pcap_linktype'] = reader.datalink()
        iterator = iter(reader)
        while True:
            try:
                _, packet = next(iterator)
            except StopIteration:
                break
            except Exception:
                counts['truncated_records'] += 1
                break
            counts['packets'] += 1
            try:
                if reader.datalink() == dpkt.pcap.DLT_EN10MB:
                    ip = dpkt.ethernet.Ethernet(packet).data
                elif reader.datalink() in (dpkt.pcap.DLT_RAW, 101):
                    ip = dpkt.ip.IP(packet) if packet[0] >> 4 == 4 else dpkt.ip6.IP6(packet)
                elif reader.datalink() == 113:
                    ip = dpkt.sll.SLL(packet).data
                else:
                    counts['unsupported_linktype_packets'] += 1
                    continue
                if not isinstance(ip, (dpkt.ip.IP, dpkt.ip6.IP6)):
                    continue
                transport = ip.data
                if isinstance(transport, dpkt.udp.UDP):
                    counts['udp_packets'] += 1
                    if transport.sport == 53 or transport.dport == 53:
                        dns = dpkt.dns.DNS(transport.data)
                        if dns.qr == dpkt.dns.DNS_Q:
                            for q in dns.qd:
                                match = category(q.name)
                                if match: counts['dns_' + match] += 1
                elif isinstance(transport, dpkt.tcp.TCP) and transport.data:
                    counts['tcp_payload_packets'] += 1
                    host = sni(transport.data)
                    if host:
                        match = category(host)
                        if match: counts['tls_sni_' + match] += 1
                    elif transport.data.startswith((b'GET ', b'POST ', b'HEAD ')):
                        for line in transport.data.split(b'\r\n'):
                            if line.lower().startswith(b'host:'):
                                host = line[5:].strip().split(b':')[0].decode('ascii', 'ignore')
                                match = category(host)
                                if match: counts['http_host_' + match] += 1
                                break
            except Exception:
                # Individual malformed, truncated or unsupported frames must not
                # invalidate counts already observed. No payload is reported.
                counts['unparsed_packets'] += 1
    return {'counts': dict(counts), 'scope': 'whole_emulator_not_app_uid',
            'limitations': ['No TLS decryption or application response bodies.',
                            'No TCP reassembly; QUIC, DoH and encrypted SNI can hide destinations.',
                            'No process attribution; other emulator applications are included.',
                            'Counters are not ad requests or absence-of-traffic proof.']}


if __name__ == '__main__':
    try:
        result = summarize(sys.argv[1])
    except Exception as e:
        result = {'error': type(e).__name__, 'scope': 'whole_emulator_not_app_uid',
                  'limitations': ['PCAP analysis failed; no network conclusions possible.']}
        Path(sys.argv[2]).write_text(json.dumps(result, indent=2) + '\n')
        print('::warning title=Emulator network analysis failed::' + type(e).__name__)
        raise SystemExit(1)
    Path(sys.argv[2]).write_text(json.dumps(result, indent=2) + '\n')
    print('::notice title=Emulator network summary::' + json.dumps(result))
