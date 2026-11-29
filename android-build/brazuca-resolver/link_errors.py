# Resolver-only helpers embedded into the ORIGINAL Brazuca default.py.
# No network hooks, DNS configuration, imports of Kodi player or addon startup.
class _SmartedLinkError(Exception):
    def __init__(self, kind, status=None):
        self.kind = kind
        self.status = status
        super().__init__(kind)


def _smarted_link_error(error):
    import socket
    import ssl
    import requests
    if isinstance(error, _SmartedLinkError):
        return error
    seen = set()
    current = error
    chain = []
    while isinstance(current, BaseException) and id(current) not in seen:
        seen.add(id(current))
        chain.append(current)
        current = getattr(current, 'reason', None) or current.__cause__ or current.__context__
    if any(isinstance(e, socket.gaierror) or type(e).__name__ == 'NameResolutionError' for e in chain):
        return _SmartedLinkError('dns')
    if any(isinstance(e, (requests.exceptions.SSLError, ssl.SSLError)) for e in chain):
        return _SmartedLinkError('tls')
    if isinstance(error, requests.exceptions.ConnectTimeout):
        return _SmartedLinkError('connect_timeout')
    if any(isinstance(e, requests.exceptions.ReadTimeout) or type(e).__name__ == 'ReadTimeoutError' for e in chain):
        return _SmartedLinkError('read_timeout')
    if isinstance(error, requests.exceptions.Timeout):
        return _SmartedLinkError('timeout')
    if isinstance(error, requests.exceptions.HTTPError):
        response = getattr(error, 'response', None)
        return _SmartedLinkError('http', getattr(response, 'status_code', None))
    if isinstance(error, requests.exceptions.TooManyRedirects):
        return _SmartedLinkError('redirect')
    if isinstance(error, requests.exceptions.ConnectionError):
        return _SmartedLinkError('tcp')
    if isinstance(error, (ValueError, KeyError, TypeError, IndexError)):
        return _SmartedLinkError('response')
    return _SmartedLinkError('resolver')


def _smarted_link_failure_message():
    import sys
    error = _smarted_link_error(sys.exc_info()[1])
    messages = {
        'dns': 'Falha ao resolver o nome do servidor (DNS).',
        'tls': 'Falha na validacao do certificado ou na conexao segura (TLS).',
        'connect_timeout': 'O servidor nao conectou dentro do prazo.',
        'read_timeout': 'O servidor nao respondeu dentro do prazo de leitura.',
        'timeout': 'A consulta ao servidor excedeu o tempo limite.',
        'tcp': 'Nao foi possivel estabelecer ou manter a conexao com o servidor.',
        'http': 'O servidor recusou a consulta ou retornou uma falha HTTP.',
        'redirect': 'A fonte retornou um redirecionamento invalido ou em ciclo.',
        'empty': 'O servidor retornou uma resposta vazia ou sem links disponiveis.',
        'url': 'A fonte retornou uma URL de reproducao invalida.',
        'response': 'A resposta da fonte nao possui o formato de links esperado.',
        'resolver': 'Nao foi possivel resolver o link fornecido pela fonte.'
    }
    message = messages[error.kind]
    if error.kind == 'http' and error.status is not None:
        message += ' Codigo: %s.' % error.status
    # Never echo full URL, auth headers, response body, cookies or exception text.
    return '[B]Nao foi possivel obter o link.[/B][CR]' + message


def _smarted_link_url(value, base=None):
    from urllib.parse import urljoin, urlsplit
    if not isinstance(value, str) or not value or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in value):
        raise _SmartedLinkError('url')
    result = urljoin(base, value) if base else value
    try:
        parsed = urlsplit(result)
        port = parsed.port
        if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username is not None or parsed.password is not None:
            raise ValueError('invalid HTTP URL')
    except ValueError:
        raise _SmartedLinkError('url')
    return result
