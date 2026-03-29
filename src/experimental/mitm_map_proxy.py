"""
Proxy MITM minimal pour Dofus Retro.
Intercepte le trafic (déjà relais, ou TLS MITM si disponible), extrait les coordonnées GDM.
Module expérimental - isolé du reste de l'application.
"""

import socket
import ssl
import threading
from typing import Optional, Tuple, Callable
from .protocol_parser import parse_server_packets

# Premier octet d'un enregistrement TLS handshake
_TLS_HANDSHAKE_FIRST_BYTE = 0x16


def _extract_sni(data: bytes) -> Optional[str]:
    """
    Extrait le SNI (Server Name Indication) du ClientHello TLS.
    Retourne le hostname ou None.
    """
    if len(data) < 45:
        return None
    try:
        # Record: type(1) version(2) length(2) = 5
        rec_len = int.from_bytes(data[3:5], "big")
        # Handshake: type(1) len(3) version(2) random(32) = 38
        # session_id_len(1) + id + cipher_suites_len(2) + suites + comp_len(1) + comp
        pos = 5
        if data[pos] != 0x01:  # ClientHello
            return None
        pos += 4  # handshake type + length
        pos += 2  # version
        pos += 32  # random
        sid_len = data[pos]
        pos += 1 + sid_len
        if pos + 2 > len(data):
            return None
        ciphers_len = int.from_bytes(data[pos : pos + 2], "big")
        pos += 2 + ciphers_len
        if pos + 1 > len(data):
            return None
        comp_len = data[pos]
        pos += 1 + comp_len
        if pos + 2 > len(data):
            return None
        ext_len = int.from_bytes(data[pos : pos + 2], "big")
        pos += 2
        end = pos + ext_len
        while pos + 4 <= end and pos + 4 <= len(data):
            ext_type = int.from_bytes(data[pos : pos + 2], "big")
            ext_size = int.from_bytes(data[pos + 2 : pos + 4], "big")
            pos += 4
            if ext_type == 0:  # server_name
                if ext_size >= 5 and pos + ext_size <= len(data):
                    list_len = int.from_bytes(data[pos : pos + 2], "big")
                    if data[pos + 2] == 0 and list_len >= 3:  # type host_name
                        name_len = int.from_bytes(data[pos + 3 : pos + 5], "big")
                        if name_len > 0 and pos + 5 + name_len <= len(data):
                            return data[pos + 5 : pos + 5 + name_len].decode("utf-8", errors="replace")
                break
            pos += ext_size
    except (IndexError, ValueError, UnicodeDecodeError):
        pass
    return None

# Coordonnées extraites (dernière carte détectée)
_last_coords: Optional[Tuple[int, int]] = None
_last_coords_from_mitm: bool = False  # True si provenant de GDM parsé, False si OCR/stale
# Upstream pour connexions directes (NoAnkama) - (host, port) ou None
_direct_upstream: Optional[Tuple[str, int]] = None
_last_coords_lock = threading.Lock()
_coords_callback: Optional[Callable[[Tuple[int, int]], None]] = None


def get_map_coordinates() -> Optional[Tuple[int, int]]:
    """
    Retourne les dernières coordonnées de carte extraites du trafic MITM.

    Returns:
        (x, y) ou None si aucune carte détectée
    """
    with _last_coords_lock:
        return _last_coords


def get_map_coordinates_source() -> str:
    """'mitm' si dernière carte venait de GDM parsé, 'ocr' ou '' sinon."""
    with _last_coords_lock:
        return "mitm" if _last_coords_from_mitm else ""


def clear_map_coordinates() -> None:
    """Réinitialise les coordonnées (utile au démarrage)."""
    global _last_coords, _last_coords_from_mitm
    with _last_coords_lock:
        _last_coords = None
        _last_coords_from_mitm = False


def set_coords_callback(cb: Optional[Callable[[Tuple[int, int]], None]]) -> None:
    """Définit un callback appelé quand de nouvelles coordonnées sont détectées."""
    global _coords_callback
    _coords_callback = cb


def set_direct_upstream(host: str, port: int = 443) -> None:
    """Configure l'upstream par défaut pour connexions directes (mode NoAnkama)."""
    global _direct_upstream
    _direct_upstream = (host, port)


def clear_direct_upstream() -> None:
    """Désactive l'upstream direct."""
    global _direct_upstream
    _direct_upstream = None


def _update_coords(coords: Tuple[int, int]) -> None:
    global _last_coords, _last_coords_from_mitm
    with _last_coords_lock:
        _last_coords = coords
        _last_coords_from_mitm = True
    _log(f"Carte GDM: [{coords[0]}, {coords[1]}]")
    if _coords_callback:
        try:
            _coords_callback(coords)
        except Exception:
            pass


def _log(msg: str) -> None:
    """Log simple pour le debug (peut être désactivé)"""
    print(f"[MITM] {msg}", flush=True)


def _relay_tls_mitm(client_sock: socket.socket, host: str, port: int) -> bool:
    """
    Terminaison TLS MITM : decrypte le trafic client, parse GDM, relay vers serveur.
    Retourne True si OK, False si échec (fallback relay brut).
    """
    try:
        from .tls_mitm_cert import get_mitm_cert_paths
        cert_path, key_path = get_mitm_cert_paths(host)
    except ImportError:
        _log("TLS MITM: cryptography manquant (pip install cryptography)")
        return False

    server_sock = None
    client_ssl = None
    server_ssl = None
    try:
        # Contexte TLS serveur (nous pour Dofus)
        server_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        server_ctx.load_cert_chain(str(cert_path), str(key_path))
        server_ctx.check_hostname = False
        server_ctx.verify_mode = ssl.CERT_NONE

        # Wrap client : Dofus pense parler au serveur Ankama (notre cert = hostname)
        client_ssl = server_ctx.wrap_socket(client_sock, server_side=True)
        _log(f"TLS handshake client OK (MITM actif)")
        print("\n  *** MITM CONNECTÉ - Détection GDM active ***\n", flush=True)

        # Connexion au vrai serveur
        server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_sock.settimeout(30)
        server_sock.connect((host, port))
        client_ctx = ssl.create_default_context()
        server_ssl = client_ctx.wrap_socket(server_sock, server_hostname=host)
        _log(f"TLS handshake upstream OK -> {host}:{port}")

        _relay_bidirectional(client_ssl, server_ssl)
        return True
    except ssl.SSLCertVerificationError as e:
        _log(f"TLS MITM: Dofus a refusé notre certificat: {e}")
        return False
    except ssl.SSLError as e:
        _log(f"TLS MITM erreur: {e}")
        return False
    except Exception as e:
        _log(f"TLS MITM erreur: {e}")
        return False
    finally:
        for s in (client_ssl, server_ssl, server_sock):
            if s:
                try:
                    s.close()
                except Exception:
                    pass


def _handle_client(client_sock: socket.socket) -> None:
    """
    Gère une connexion client.
    Supporte: TLS MITM (NoAnkama), HTTP CONNECT, relay direct brut.
    """
    _log("Connexion reçue (client -> proxy)")
    # Peek pour détecter TLS sans consommer
    try:
        first = client_sock.recv(1, socket.MSG_PEEK)
    except Exception:
        client_sock.close()
        return
    if not first:
        client_sock.close()
        return

    is_tls = first[0] == _TLS_HANDSHAKE_FIRST_BYTE

    # TLS + upstream configuré -> MITM (termine TLS, decrypte, parse GDM)
    if is_tls and _direct_upstream:
        default_host, default_port = _direct_upstream
        host, port = default_host, default_port
        try:
            peek = client_sock.recv(1024, socket.MSG_PEEK)
            sni = _extract_sni(peek)
            if sni:
                host = sni
                _log(f"SNI détecté: {host}")
        except Exception:
            pass
        if _relay_tls_mitm(client_sock, host, port):
            return
        _log("TLS MITM échoué (Dofus refuse notre cert?). Fermeture connexion.")
        print("  >>> MITM ÉCHOUÉ - Utilisation OCR <<<", flush=True)
        try:
            client_sock.close()
        except Exception:
            pass
        return

    # Relay direct brut (fallback)
    if _direct_upstream:
        host, port = _direct_upstream
        try:
            initial = client_sock.recv(4096)
            if not initial:
                client_sock.close()
                return
            server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            server_sock.settimeout(30)
            server_sock.connect((host, port))
            server_sock.sendall(initial)
            _log(f"Relay direct vers {host}:{port} (trafic chiffré, pas de GDM)")
            print("  >>> Relay brut - pas de GDM, utilise OCR <<<", flush=True)
            _relay_bidirectional(client_sock, server_sock)
            return
        except Exception as e:
            _log(f"Upstream {host}:{port} erreur: {e}")
        client_sock.close()
        return

    # HTTP CONNECT
    try:
        initial = client_sock.recv(4096)
    except Exception:
        client_sock.close()
        return
    if not initial:
        client_sock.close()
        return

    server_sock = None
    try:
        text = initial.decode("utf-8", errors="replace")
        if text.upper().startswith("CONNECT "):
            _log("Connexion HTTP CONNECT")
            parts = text.split(" ", 2)
            if len(parts) >= 2:
                host_port = parts[1].strip().split(":")
                if len(host_port) >= 2:
                    host = host_port[0]
                    port = int(host_port[1])
                    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    server_sock.settimeout(30)
                    server_sock.connect((host, port))
                    client_sock.send(b"HTTP/1.0 200 OK\r\n\r\n")
                    _relay_bidirectional(client_sock, server_sock)
                    return
        client_sock.close()
    except Exception:
        try:
            client_sock.close()
        except Exception:
            pass
        if server_sock:
            try:
                server_sock.close()
            except Exception:
                pass


def _relay_bidirectional(client_sock: socket.socket, server_sock: socket.socket) -> None:
    """Relaye dans les deux sens en parsant le flux serveur -> client."""
    # Lancer 2 threads pour relayer dans chaque sens
    def client_to_server():
        try:
            while True:
                data = client_sock.recv(4096)
                if not data:
                    break
                server_sock.sendall(data)
        except Exception:
            pass

    def server_to_client():
        try:
            while True:
                data = server_sock.recv(4096)
                if not data:
                    break
                coords = parse_server_packets(data)
                if coords is not None:
                    _update_coords(coords)
                client_sock.sendall(data)
        except Exception:
            pass

    t1 = threading.Thread(target=client_to_server, daemon=True)
    t2 = threading.Thread(target=server_to_client, daemon=True)
    t1.start()
    t2.start()
    t1.join()
    t2.join()
    try:
        client_sock.close()
        server_sock.close()
    except Exception:
        pass


class MitmMapProxy:
    """
    Proxy MITM pour Dofus Retro.
    Écoute sur un port, relaie le trafic et extrait les coordonnées de carte.
    """

    def __init__(self, host: str = "127.0.0.1", port: int = 5555):
        self._host = host
        self._port = port
        self._sock: Optional[socket.socket] = None
        self._thread: Optional[threading.Thread] = None
        self._running = False

    @property
    def is_running(self) -> bool:
        return self._running

    def start(self) -> bool:
        """Démarre le proxy."""
        if self._running:
            return True
        try:
            self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self._sock.bind((self._host, self._port))
            self._sock.listen(5)
            self._sock.settimeout(1.0)
            self._running = True
            self._thread = threading.Thread(target=self._accept_loop, daemon=True)
            self._thread.start()
            return True
        except Exception as e:
            print(f"[MITM] Erreur démarrage: {e}")
            return False

    def _accept_loop(self) -> None:
        while self._running and self._sock:
            try:
                client, _ = self._sock.accept()
                threading.Thread(
                    target=_handle_client,
                    args=(client,),
                    daemon=True,
                ).start()
            except socket.timeout:
                continue
            except Exception:
                if self._running:
                    break

    def stop(self) -> None:
        """Arrête le proxy."""
        self._running = False
        if self._sock:
            try:
                self._sock.close()
            except Exception:
                pass
            self._sock = None
        if self._thread:
            self._thread.join(timeout=2)
            self._thread = None
