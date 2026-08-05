from functools import lru_cache
from .models import AppConfig

@lru_cache(maxsize=1)
def _get_lan_ip():
    """IP locale du PC sur le réseau (ex. 192.168.1.50)."""
    try:
        import socket
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return None

def app_base_url(request):
    """IP locale disponible dans les templates : {{ app_base_url }}."""
    return {'app_base_url': _get_lan_ip()}

def app_config(request):
    config = AppConfig.objects.first()
    if not config:
        config = AppConfig.objects.create(app_name='WIBABI')
    return {'app_config': config}


def obr_mode(request):
    """Ajoute obr_live (bool) et obr_label (LIVE/TEST) au contexte."""
    result = {'obr_live': False, 'obr_label': 'TEST'}
    if not request.user.is_authenticated:
        return result
    societe = getattr(request.user, 'societe', None)
    if not societe:
        return result
    live = bool(societe.obr_mode_production)
    return {'obr_live': live, 'obr_label': 'LIVE' if live else 'TEST'}
