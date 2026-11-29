import socket
import tempfile
import unittest
from pathlib import Path

try:
    import dpkt
except ImportError:
    dpkt = None


@unittest.skipIf(dpkt is None, 'dpkt is needed for network diagnostic tests')
class NetworkSummaryTests(unittest.TestCase):
    def test_dns_counters_do_not_prove_traffic_absence_or_attribute_app(self):
        from summarize_ad_pcap import summarize
        packet_path = Path(tempfile.mkdtemp()) / 'network.pcap'
        dns = dpkt.dns.DNS(id=1, qd=[dpkt.dns.DNS.Q(name='vast.yomeno.xyz'),
                                     dpkt.dns.DNS.Q(name='pagead2.googlesyndication.com')])
        udp = dpkt.udp.UDP(sport=1234, dport=53, data=bytes(dns))
        udp.ulen = len(udp)
        ip = dpkt.ip.IP(src=socket.inet_aton('10.0.0.2'), dst=socket.inet_aton('8.8.8.8'), p=17, data=udp)
        ip.len = len(ip)
        packet = dpkt.ethernet.Ethernet(src=b'\x00'*6, dst=b'\x01'*6, type=dpkt.ethernet.ETH_TYPE_IP, data=ip)
        with packet_path.open('wb') as f:
            writer = dpkt.pcap.Writer(f)
            writer.writepkt(bytes(packet))
        result = summarize(packet_path)
        self.assertEqual(result['counts']['dns_vast_host'], 1)
        self.assertEqual(result['counts']['dns_google_ads_host'], 1)
        self.assertEqual(result['scope'], 'whole_emulator_not_app_uid')
        self.assertIn('No process attribution', result['limitations'][2])

    def test_suffix_requires_domain_boundary(self):
        from summarize_ad_pcap import category
        self.assertEqual(category('adservice.google.com'), 'google_ads_host')
        self.assertIsNone(category('notdoubleclick.net'))
        self.assertIsNone(category('vast.yomeno.xyz.attacker.example'))


if __name__ == '__main__':
    unittest.main()
