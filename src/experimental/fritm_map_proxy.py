"""
Proxy MITM via Frida (fritm) pour Dofus Retro.
Intercepte le trafic au niveau socket (avant chiffrement) et extrait les paquets GDM.
Nécessite: pip install fritm frida
"""

import select
import threading
from typing import Optional, Tuple, Callable

FRITM_AVAILABLE = False
try:
    import fritm
    FRITM_AVAILABLE = True
except ImportError:
    pass

from .protocol_parser import parse_server_packets

# Coordonnées extraites (dernière carte détectée)
_last_coords: Optional[Tuple[int, int]] = None
_last_coords_lock = threading.Lock()
_coords_callback: Optional[Callable[[Tuple[int, int]], None]] = None


def get_map_coordinates() -> Optional[Tuple[int, int]]:
    """Retourne les dernières coordonnées extraites du trafic MITM."""
    with _last_coords_lock:
        return _last_coords


def set_coords_callback(cb: Optional[Callable[[Tuple[int, int]], None]]) -> None:
    """Définit un callback appelé quand de nouvelles coordonnées sont détectées."""
    global _coords_callback
    _coords_callback = cb


def _update_coords(coords: Tuple[int, int]) -> None:
    global _last_coords
    with _last_coords_lock:
        _last_coords = coords
    print(f"[Fritm] Carte détectée: [{coords[0]}, {coords[1]}]")
    if _coords_callback:
        try:
            _coords_callback(coords)
        except Exception:
            pass


def _relay_and_parse(so_client, so_server) -> None:
    """
    Relaye le trafic client<->serveur et parse les paquets GDM côté serveur->client.
    """
    conns = [so_client, so_server]
    other = {so_client: so_server, so_server: so_client}
    active = True
    try:
        while active:
            rlist, _, xlist = select.select(conns, [], conns)
            if xlist or not rlist:
                break
            for r in rlist:
                data = r.recv(8192)
                if not data:
                    active = False
                    break
                # Parse GDM si données viennent du serveur (serveur -> client)
                if r is so_server:
                    coords = parse_server_packets(data)
                    if coords is not None:
                        _update_coords(coords)
                other[r].sendall(data)
    finally:
        for c in conns:
            try:
                c.close()
            except Exception:
                pass


class FritmMapProxy:
    """
    Proxy MITM Frida pour Dofus Retro.
    Hook le processus Dofus pour rediriger le trafic vers notre proxy,
    permettant d'extraire les coordonnées des paquets GDM.
    """

    def __init__(
        self,
        port: int = 5555,
        dofus_path: Optional[str] = None,
        mode: str = "attach",
        process_name: Optional[str] = None,
    ):
        """
        Args:
            port: Port du proxy (Dofus sera redirigé vers 127.0.0.1:port)
            dofus_path: Chemin vers Dofus.exe (obligatoire en mode spawn)
            mode: "attach" (hook un Dofus déjà lancé) ou "spawn" (lancer Dofus via le hook)
            process_name: Nom du processus ou PID pour attach (ex: DofusRetro.exe, Dofus.exe, ou 1234)
        """
        self._port = port
        self._dofus_path = dofus_path or ""
        self._mode = mode
        self._process_name = process_name
        self._proxy_thread: Optional[threading.Thread] = None
        self._hook_thread: Optional[threading.Thread] = None
        self._running = False

    @property
    def is_running(self) -> bool:
        return self._running

    def start(self) -> bool:
        """Démarre le proxy et le hook Frida."""
        if not FRITM_AVAILABLE:
            print("[Fritm] fritm non installé. pip install fritm frida")
            return False

        if self._running:
            return True

        if self._mode == "spawn" and not self._dofus_path:
            print("[Fritm] Chemin Dofus requis en mode spawn.")
            return False

        self._running = True

        def run_proxy():
            try:
                fritm.start_proxy_server(_relay_and_parse, self._port)
            except Exception as e:
                if self._running:
                    print(f"[Fritm] Erreur proxy: {e}")

        def run_hook():
            import time
            time.sleep(0.5)  # Laisser le proxy démarrer
            try:
                if self._mode == "spawn":
                    path = _resolve_spawn_path()
                    if path:
                        print("[Fritm] Spawn: si le jeu s'ouvre mais ne se connecte pas, utilise attach.")
                        fritm.spawn_and_hook(path, self._port)
                        print(f"[Fritm] Hook actif (spawn: {path})")
                    else:
                        print("[Fritm] Exécutable introuvable. Vérifie le chemin (ex: DofusRetro.exe).")
                else:
                    procs = [self._process_name] if self._process_name else ["Dofus Retro.exe", "DofusRetro.exe", "Dofus.exe"]
                    # PID si c'est un nombre
                    if self._process_name and self._process_name.isdigit():
                        procs = [int(self._process_name)]
                    for proc in procs:
                        for attempt in range(5):
                            try:
                                fritm.hook(proc, self._port)
                                print(f"[Fritm] Hook actif (attach: {proc})")
                                return
                            except Exception:
                                if attempt < 4:
                                    time.sleep(1.5)
                                continue
                    print(
                        "[Fritm] Processus Dofus introuvable. Lance le jeu puis reessaie (mode attach).\n"
                        "        pour voir le nom exact, puis --process NOM"
                    )
            except Exception as e:
                if self._running:
                    print(f"[Fritm] Erreur hook: {e}")
                self._running = False

        def _resolve_spawn_path() -> Optional[str]:
            """Résout le chemin vers l'exécutable (DofusRetro.exe ou Dofus.exe)."""
            from pathlib import Path
            p = Path(self._dofus_path.strip())
            if p.is_file():
                return str(p)
            # Si c'est un dossier, chercher l'exe dedans
            if p.is_dir():
                candidates = [
                    p / "DofusRetro.exe", p / "Dofus.exe",
                    p / "retro" / "DofusRetro.exe", p / "retro" / "Dofus.exe",
                    p / "resources" / "app" / "retro" / "DofusRetro.exe",
                ]
                for c in candidates:
                    if c.is_file():
                        return str(c)
            # Si chemin incomplet (ex: "Dofus.exe" dans un dossier), essayer le parent
            if p.name.lower().endswith(".exe") and p.parent.is_dir():
                for name in ("DofusRetro.exe", "Dofus.exe"):
                    candidate = p.parent / name
                    if candidate.is_file():
                        return str(candidate)
            return None

        self._proxy_thread = threading.Thread(target=run_proxy, daemon=True)
        self._hook_thread = threading.Thread(target=run_hook, daemon=True)
        self._proxy_thread.start()
        self._hook_thread.start()
        return True

    def stop(self) -> None:
        """Arrête le proxy (le hook reste actif jusqu'à fermeture de Dofus)."""
        self._running = False
        # On ne peut pas arrêter proprement fritm.start_proxy_server
        # Le thread daemon se terminera à la sortie de l'app
        self._proxy_thread = None
        self._hook_thread = None
