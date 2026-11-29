#!/usr/bin/env python3
"""One live VAST tag request from CI; not a device/playback test."""
import json
from pathlib import Path
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

URL = 'https://vast.yomeno.xyz/vast?spot_id=1508180'
result = {'source': 'CI host; not the SMARTEDTV app', 'requests': 1,
          'playback': 'not performed', 'tracking': 'not performed'}
try:
    req = Request(URL, headers={'User-Agent': 'SMARTEDTV-VAST-test/1.0'})
    with urlopen(req, timeout=20) as response:
        result['http_status'] = response.status
        data = response.read(2 * 1024 * 1024 + 1)
    result['response_bytes'] = len(data)
    if len(data) > 2 * 1024 * 1024:
        result['classification'] = 'response_too_large'
    else:
        root = ET.fromstring(data)
        def elements(name):
            return [n for n in root.iter() if n.tag.rsplit('}', 1)[-1] == name]
        result.update(root=root.tag.rsplit('}', 1)[-1], ads=len(elements('Ad')),
                      wrappers=len(elements('Wrapper')), inline=len(elements('InLine')),
                      media_files=len(elements('MediaFile')), impressions=len(elements('Impression')))
        if result['root'] != 'VAST':
            result['classification'] = 'not_vast'
        elif result['ads'] == 0:
            result['classification'] = 'no_ad_in_response'
        elif result['wrappers']:
            result['classification'] = 'wrapper_present_not_followed'
        elif result['inline']:
            result['classification'] = 'inline_present_not_played'
        else:
            result['classification'] = 'unclassified_ad'
except HTTPError as e:
    result.update(http_status=e.code, classification='http_error')
except ET.ParseError:
    result['classification'] = 'invalid_xml'
except (URLError, TimeoutError, OSError) as e:
    result.update(classification='request_failed', error_type=type(e).__name__)
Path(sys.argv[1]).write_text(json.dumps(result, indent=2) + '\n')
print('::notice title=Live VAST endpoint outside app::' + json.dumps(result))
