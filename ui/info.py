"""Pantalla Información — Hua4GMon nueva (Paso 3).

Tarjetas con los datos reales que el núcleo ya entrega: estación,
mejores celdas de la sesión, SIM y dispositivo, estado del módem,
velocidades, tráfico, modulación, MIMO y RRC. Nada inventado: si el
núcleo no entrega un dato, se muestra «—» o «Sin datos».

Los valores se actualizan por filas (sin reconstruir la pantalla);
solo la lista de mejores celdas se reconstruye cuando cambia.
"""
from __future__ import annotations

import time

from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

from core.parsers import format_modulation
from ui.common import (
    DemoPill,
    _fmt_num,
    _kv_row,
    _label,
    _section_card,
    _wrap_label,
    fmt_bytes,
    fmt_rate,
    fmt_seconds,
    fmt_val,
)
from ui.theme import BG, GRAY

RAT_ES = {"lte": "4G LTE", "nr_nsa": "5G NSA", "nr_sa": "5G SA"}

# (clave, etiqueta) por sección.
_STATION = [
    ("operator", "Operador"), ("plmn", "PLMN"), ("rat", "Tecnología"),
    ("enb_cid", "eNb:CID"), ("tac", "TAC"), ("pci", "PCI"),
    ("earfcn", "EARFCN"), ("freq", "Frecuencia"), ("band", "Banda"),
    ("eci", "Cell ID (ECI)"),
]
_NR = [
    ("nr_band", "Banda NR"), ("nr_rsrp", "RSRP NR"), ("nr_sinr", "SINR NR"),
    ("nr_rsrq", "RSRQ NR"), ("nr_arfcn", "NR-ARFCN"), ("nr_pci", "PCI NR"),
    ("nr_bw", "Ancho NR"),
]
_SIM = [
    ("model", "Modelo"), ("serial", "N.º de serie"), ("imei", "IMEI"),
    ("imsi", "IMSI (SIM)"), ("iccid", "ICCID (SIM)"),
    ("msisdn", "N.º de teléfono"), ("fw", "Firmware"), ("hw", "Hardware"),
]
_MODEM = [
    ("registration", "Registro"), ("connection", "Conexión"),
    ("data", "Datos móviles"), ("temp", "Temperatura"),
]
_SPEED = [
    ("dl_rate", "Descarga"), ("ul_rate", "Subida"),
    ("total_dl", "Total descarga"), ("total_ul", "Total subida"),
    ("month_dl", "Mes descarga"), ("month_ul", "Mes subida"),
    ("conn_time", "Tiempo conectado"),
]
_RADIO = [
    ("dl_mcs", "MCS bajada"), ("ul_mcs", "MCS subida"),
    ("cqi0", "CQI 0"), ("cqi1", "CQI 1"), ("tm", "Modo transmisión"),
    ("mimo", "MIMO"), ("nr_rank", "Rank NR"), ("txpower", "Potencia TX"),
    ("rrc", "RRC"), ("dl_bw", "Ancho DL"), ("ul_bw", "Ancho UL"),
]


class InfoScreen(Screen):
    """Información del módem y de la sesión."""

    def __init__(self, app, **kwargs) -> None:
        super().__init__(**kwargs)
        self.app = app
        self._values: dict[str, Label] = {}
        self._device_info: dict = {}
        self._last_snap = None
        self._cells_signature = None

        with self.canvas.before:
            Color(*BG)
            self._bg_rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=lambda i, p: setattr(self._bg_rect, "pos", p),
                  size=lambda i, s: setattr(self._bg_rect, "size", s))

        scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False)
        self.scroll = scroll
        box = BoxLayout(orientation="vertical", spacing=dp(16),
                        padding=(dp(16), dp(16), dp(16), dp(110)),
                        size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))
        scroll.add_widget(box)
        self.add_widget(scroll)

        box.add_widget(_label("Información", size=28, bold=True, height=40))

        # Banner DEMO (oculto salvo modo de prueba).
        self.demo_pill = DemoPill()
        box.add_widget(self.demo_pill)

        for title, rows in (
                ("Estación", _STATION), ("5G NR", _NR),
                ("SIM y dispositivo", _SIM), ("Estado del módem", _MODEM),
                ("Velocidades", _SPEED), ("Modulación · MIMO · RRC", _RADIO)):
            card, body = _section_card(title)
            for key, label_text in rows:
                row, value = _kv_row(label_text)
                body.add_widget(row)
                self._values[key] = value
            if title == "5G NR":
                self._nr_card = card
                card.opacity = 0
                card.height = 0
                card.disabled = True
            box.add_widget(card)

        # Mejores celdas de la sesión.
        cells_card, self._cells_body = _section_card("Mejores celdas")
        self._cells_empty = _label("Sin datos todavía", size=14,
                                   color=GRAY, height=22)
        self._cells_body.add_widget(self._cells_empty)
        box.add_widget(cells_card)

        self.status_lbl = _label("Sin datos", size=13, color=GRAY,
                                 height=20)
        box.add_widget(self.status_lbl)
        self.reset()

    def scroll_to_bottom(self) -> None:
        """Baja el scroll al final (solo para verificar)."""
        self.scroll.scroll_y = 0

    # ---- estado ----

    def set_demo(self, demo: bool) -> None:
        self.demo_pill.set_visible(demo)

    def reset(self) -> None:
        self.demo_pill.set_visible(False)
        self._device_info = {}
        self._last_snap = None
        self._cells_signature = None
        for value in self._values.values():
            value.text = "—"
        self._nr_card.opacity = 0
        self._nr_card.height = 0
        self._nr_card.disabled = True
        self._cells_body.clear_widgets()
        self._cells_body.add_widget(self._cells_empty)
        self.status_lbl.text = "Sin datos"

    def set_device_info(self, info: dict) -> None:
        self._device_info = dict(info or {})
        self._fill_sim()

    # ---- actualización con snapshots reales ----

    def update_snapshot(self, snap, state, device_info: dict | None = None) -> None:
        self._last_snap = snap
        if device_info is not None:
            self._device_info = dict(device_info)
        v = self._values
        setv = lambda key, text: v[key].__setattr__("text", text)

        # Estación.
        setv("operator", fmt_val(snap.operator))
        setv("plmn", fmt_val(snap.plmn))
        setv("rat", RAT_ES.get(snap.rat or "", (snap.rat or "").upper())
             or "—")
        if snap.enodeb is not None and snap.sector is not None:
            setv("enb_cid", f"{snap.enodeb}:{snap.sector}")
        else:
            setv("enb_cid", "—")
        setv("tac", fmt_val(snap.tac))
        setv("pci", "—" if snap.pci is None else str(snap.pci))
        setv("earfcn", "—" if snap.earfcn is None else str(snap.earfcn))
        setv("freq", "—" if snap.freq_mhz is None
             else f"{snap.freq_mhz:g} MHz".replace(".", ","))
        setv("band", snap.band_label or "—")
        setv("eci", "—" if snap.cell_id is None else str(snap.cell_id))

        # 5G NR (solo si el módem entrega datos NR).
        if snap.has_nr:
            self._nr_card.opacity = 1
            self._nr_card.disabled = False
            self._nr_card.height = self._nr_card.minimum_height
            setv("nr_band", snap.nr_band_label or "—")
            setv("nr_rsrp", _fmt_num(snap.nr_rsrp) +
                 (" dBm" if snap.nr_rsrp is not None else ""))
            setv("nr_sinr", _fmt_num(snap.nr_sinr) +
                 (" dB" if snap.nr_sinr is not None else ""))
            setv("nr_rsrq", _fmt_num(snap.nr_rsrq, 1) +
                 (" dB" if snap.nr_rsrq is not None else ""))
            setv("nr_arfcn", "—" if snap.nr_arfcn is None
                 else str(snap.nr_arfcn))
            setv("nr_pci", "—" if snap.nr_pci is None else str(snap.nr_pci))
            setv("nr_bw", fmt_val(snap.nr_bandwidth))
        else:
            self._nr_card.opacity = 0
            self._nr_card.height = 0
            self._nr_card.disabled = True

        self._fill_sim()

        # Estado del módem.
        if snap.registration == "registered":
            setv("registration", "Registrado")
        elif snap.registration == "unregistered":
            setv("registration", "Sin registro")
        else:
            setv("registration", "Sin confirmar")
        if snap.connection == 901:
            setv("connection", "Conectado (901)")
        elif snap.connection == 900:
            setv("connection", "Conectando… (900)")
        elif snap.connection in (902, 903):
            setv("connection", "Sin internet")
        elif snap.connection is None:
            setv("connection", "—")
        else:
            setv("connection", f"Código {snap.connection}")
        if snap.data_enabled is True:
            setv("data", "Sí")
        elif snap.data_enabled is False:
            setv("data", "No")
        else:
            setv("data", "—")
        setv("temp", fmt_val(snap.temperature))

        # Velocidades y tráfico.
        setv("dl_rate", fmt_rate(snap.dl_rate))
        setv("ul_rate", fmt_rate(snap.ul_rate))
        setv("total_dl", fmt_bytes(snap.total_dl))
        setv("total_ul", fmt_bytes(snap.total_ul))
        setv("month_dl", fmt_bytes(snap.month_dl))
        setv("month_ul", fmt_bytes(snap.month_ul))
        setv("conn_time", fmt_seconds(snap.connect_time))

        # Modulación, MIMO y RRC. La modulación cruda del módem es una
        # cadena larga («mcsDownCarrier1Code0:27@256QAM …»): se muestra
        # con el formateador del núcleo («256QAM (MCS 27)»).
        setv("dl_mcs", format_modulation(snap.dl_mcs) or fmt_val(snap.dl_mcs))
        setv("ul_mcs", format_modulation(snap.ul_mcs, uplink=True)
             or fmt_val(snap.ul_mcs))
        setv("cqi0", "—" if snap.cqi0 is None else str(snap.cqi0))
        setv("cqi1", "—" if snap.cqi1 is None else str(snap.cqi1))
        if snap.tm is not None:
            setv("tm", f"TM{snap.tm}")
        else:
            setv("tm", fmt_val(snap.transmode))
        setv("mimo", fmt_val(snap.mimo_matrix))
        setv("nr_rank", "—" if snap.nr_rank is None else str(snap.nr_rank))
        if snap.pusch_dbm is not None:
            setv("txpower", f"{snap.pusch_dbm:g} dBm".replace(".", ","))
        else:
            setv("txpower", fmt_val(snap.txpower))
        setv("rrc", fmt_val(snap.rrc))
        setv("dl_bw", fmt_val(snap.dl_bandwidth))
        setv("ul_bw", fmt_val(snap.ul_bandwidth))

        # Mejores celdas de la sesión.
        self._refresh_cells(state)

        self.status_lbl.text = (
            "Última actualización: "
            + time.strftime("%H:%M:%S", time.localtime()))

    def _fill_sim(self) -> None:
        info = self._device_info
        v = self._values
        v["model"].text = fmt_val(info.get("DeviceName"))
        v["serial"].text = fmt_val(info.get("SerialNumber"))
        v["imei"].text = fmt_val(info.get("Imei"))
        v["imsi"].text = fmt_val(info.get("Imsi"))
        v["iccid"].text = fmt_val(info.get("Iccid"))
        v["msisdn"].text = fmt_val(info.get("Msisdn"))
        v["fw"].text = fmt_val(info.get("SoftwareVersion"))
        v["hw"].text = fmt_val(info.get("HardwareVersion"))

    def _refresh_cells(self, state) -> None:
        if state is None:
            return
        cells = state.top_cells()
        signature = tuple(
            (str(c.key), c.best_sinr, c.best_rsrp, c.samples,
             c.is_current(self._last_snap)) for c in cells)
        if signature == self._cells_signature:
            return
        self._cells_signature = signature
        body = self._cells_body
        body.clear_widgets()
        if not cells:
            body.add_widget(self._cells_empty)
            return
        for index, cell in enumerate(cells, 1):
            if cell.key.nr:
                ident = (f"NCI {cell.key.identity}"
                         if cell.key.identity is not None else "NCI —")
            elif cell.enodeb is not None and cell.sector is not None:
                ident = f"eNb {cell.enodeb}:{cell.sector}"
            elif cell.cell_id is not None:
                ident = f"CI {cell.cell_id}"
            else:
                ident = "Celda —"
            current = " · Actual" if cell.is_current(self._last_snap) else ""
            title = _wrap_label(
                f"{index}. {ident} · {cell.band_label}{current}",
                size=14, bold=True)
            body.add_widget(title)
            best_sinr = ("—" if cell.best_sinr is None
                         else f"{cell.best_sinr:g} dB".replace(".", ","))
            best_rsrp = ("—" if cell.best_rsrp is None
                         else f"{cell.best_rsrp:g} dBm".replace(".", ","))
            detail = _label(
                f"SINR máx {best_sinr} · RSRP máx {best_rsrp} · "
                f"{cell.samples} muestras",
                size=13, color=GRAY, height=20)
            body.add_widget(detail)
