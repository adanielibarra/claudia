"""Home tab: logos, artwork, language selector and instructions."""

import configparser
import os

from qgis.PyQt.QtCore import Qt, pyqtSignal
from qgis.PyQt.QtGui import QPixmap
from qgis.PyQt.QtWidgets import (QComboBox, QFrame, QHBoxLayout, QLabel,
                                 QTextBrowser, QVBoxLayout, QWidget)

from ..core import i18n
from ..core.compat import qenum
from .translatable import Translatable

PLUGIN_DIR = os.path.dirname(os.path.dirname(__file__))
LOGO_HEIGHT = 64


def plugin_version():
    cp = configparser.ConfigParser()
    try:
        cp.read(os.path.join(PLUGIN_DIR, "metadata.txt"), encoding="utf-8")
        return cp.get("general", "version")
    except Exception:
        return "?"


HTML = {
    "es": """
<h3>Qué es CLAUDIA</h3>
<p><b>C</b>anopy <b>L</b>ayer <b>A</b>nalysis <b>U</b>sing
<b>D</b>ual-season <b>I</b>magery and <b>A</b>mplitude (análisis de la capa de copas con imágenes de dos
estaciones y amplitud). Localiza arbolado con
Sentinel-2 comparando dos momentos del año: el final de la temporada seca y
el final de las lluvias. Lo que está verde en las dos es <b>perenne</b>; lo
que solo está verde en lluvias es <b>estacional</b> (la <i>amplitud</i> es esa
subida de secas a lluvias, y también la señal del radar), y para saber si es
árbol caducifolio o pasto se usa el radar de Sentinel-1 y un mapa de altura
de dosel.</p>

<h3>Pestaña 1 · Imágenes</h3>
<ol>
<li>Elige una capa de <b>polígonos</b> con la zona de trabajo.</li>
<li>Ventanas: por defecto las de Tamaulipas (secas: 15 de marzo a 15 de
mayo; lluvias: 25 de septiembre a 10 de noviembre). Cámbialas si trabajas en
otro clima.</li>
<li>Elige índices y carpeta, y pulsa <i>Descargar y componer</i>. Por cada
pasada del satélite se baja primero la máscara de nubes (SCL) de la zona;
si no hay bastante cielo despejado se descarta sin bajar más.</li>
<li>Resultado: en <code>compuestos/</code> la mediana de cada índice en cada
ventana y el número de fechas despejadas por píxel (<code>n_obs</code>);
en <code>escenas.csv</code> todas las pasadas y el motivo de cada
descarte.</li>
</ol>

<p>Antes de una descarga larga, <i>Probar conexión</i> comprueba las cuatro
fuentes (Sentinel-2, Planetary Computer, altura de Meta y DEM).</p>

<h3>Pestaña 2 · Perennes</h3>
<p>Perenne = índice de verdor alto en secas <b>y</b> en lluvias. Opcional:
NDMI de secas alto (agua en la copa: separa lo regado del matorral que
aguanta verde pero seco) y BSI como máscara de suelo desnudo.</p>
<p><b>Coníferas</b>: dentro de lo perenne, las que tienen el infrarrojo
cercano (NIR) más bajo, opcionalmente por encima de una altitud mínima
(DEM de Copernicus, 30 m). Las que caen en una ladera en sombra salen como
<b>dudosas</b>, porque la sombra también oscurece el NIR.</p>
<p><b>Dudoso</b>: píxeles con menos fechas despejadas de las pedidas
(2 por defecto) en alguna ventana.</p>

<h3>Pestaña 3 · Caducifolios</h3>
<p>Estacional = verde en lluvias, bastante más que en secas, y no perenne.
Con solo dos fechas, un árbol caducifolio y un pastizal o un sorgo de
temporal se parecen mucho. Por eso hay dos filtros:</p>
<ul>
<li><b>Radar Sentinel-1 (VH) en secas</b>: responde a ramas y troncos aunque
el árbol no tenga hojas. Necesita una clave de Planetary Computer.</li>
<li><b>Altura de dosel</b> (mapa global WRI/Meta, 1 m): quita lo bajo.
Es una sola foto de varios años (sobre todo 2018 a 2020).</li>
</ul>
<p>Lo que pasa los filtros sale como <b>caducifolio leñoso candidato</b>; lo
que no, como <b>estacional sin confirmar</b>.</p>
<p><b>Alto / bajo</b>: con la altura de dosel, lo perenne de hoja ancha y lo
caducifolio se separan en alto y bajo (6 m por defecto). Bajo no quiere
decir cultivo: el matorral y la selva baja también son bajos.</p>

<h3>Pestaña 4 · Informe</h3>
<p>Un PDF con índice paginado (resumen, zona, datos, método con los
umbrales usados, mapas, superficies, superficies por grupo, histogramas,
calidad, limitaciones, cita y anexos) y las tablas en Excel (.xlsx) o
GeoPackage. Para las superficies por municipio o parcela, elige una capa de
polígonos y el campo. Todo va a la subcarpeta <code>informe/</code>.</p>

<h3>Umbrales</h3>
<ul>
<li><b>Manuales</b>: los que escribes. Los de fábrica son un punto de
partida, <b>no están calibrados</b> para ninguna zona.</li>
<li><b>Otsu</b>: un umbral por variable a partir de su histograma en tu
zona. Supone que hay dos grupos; si casi todo es de un tipo, el umbral no
tiene sentido (el registro lo avisa).</li>
<li><b>Solo métricas</b>: no clasifica; deja los rásters para que decidas
tú.</li>
</ul>

<h3>Limitaciones</h3>
<ul>
<li>A 10 m un píxel mezcla copa y suelo; árboles sueltos se ven mal.</li>
<li>Caña de azúcar, sorgo de riego y olivo regado pueden salir como
perennes.</li>
<li>Sin datos de campo no hay forma de saber la exactitud del mapa.</li>
<li>Las bandas de 20 m (B8A, B11) se pasan a 10 m con interpolación
bilineal: NDMI y BSI tienen en realidad 20 m.</li>
</ul>

<h3>Créditos</h3>
<p>Daniel Ibarra-Marinas, Alejandro Fenollar-Rueda, Saida Lucero Contreras
Mata, María Cristina Nicolás Rodríguez y Jailene Marlen Jaramillo Pérez.<br>
Facultad de Ingeniería y Ciencias, Universidad Autónoma de Tamaulipas.</p>
<p>Datos: contiene datos modificados de Copernicus Sentinel [año de los
datos], servidos por Earth Search (Element 84) y Microsoft Planetary
Computer. Altura de dosel: Meta y World Resources Institute (2024), High
Resolution Canopy Height Maps.</p>
""",
    "en": """
<h3>What CLAUDIA is</h3>
<p><b>C</b>anopy <b>L</b>ayer <b>A</b>nalysis <b>U</b>sing
<b>D</b>ual-season <b>I</b>magery and <b>A</b>mplitude. It finds tree
cover with Sentinel-2 by comparing two moments of the year: the end of the
dry season and the end of the rains. Green in both means
<b>evergreen</b>; green only in the rains means <b>seasonal</b> (the <i>amplitude</i> is that
rise from dry to rains, and also the radar signal), and to tell
a deciduous tree from grass it uses Sentinel-1 radar and a canopy height
map.</p>

<h3>Tab 1 · Images</h3>
<ol>
<li>Choose a <b>polygon</b> layer with the study area.</li>
<li>Windows: Tamaulipas by default (dry: 15 March to 15 May; rains: 25
September to 10 November). Change them for another climate.</li>
<li>Choose indices and folder and press <i>Download and composite</i>. For
each satellite pass the cloud mask (SCL) of the area is read first; if
there is not enough clear sky the pass is skipped.</li>
<li>Result: in <code>compuestos/</code> the median of each index in each
window and the number of clear dates per pixel (<code>n_obs</code>); in
<code>escenas.csv</code> every pass and the reason for each skip.</li>
</ol>

<p>Before a long download, <i>Test connection</i> checks the four sources
(Sentinel-2, Planetary Computer, Meta height and DEM).</p>

<h3>Tab 2 · Evergreen</h3>
<p>Evergreen = high greenness in the dry season <b>and</b> in the rains.
Optional: high dry-season NDMI (canopy water: separates irrigated trees
from shrubs that stay green but dry) and BSI as a bare-soil mask.</p>
<p><b>Conifers</b>: among the evergreen pixels, those with lower near
infrared (NIR), optionally above a minimum elevation (Copernicus DEM, 30
m). Those on a shaded slope are <b>doubtful</b>, because shade also
darkens the NIR.</p>
<p><b>Dubious</b>: pixels with fewer clear dates than requested (2 by
default) in either window.</p>

<h3>Tab 3 · Deciduous</h3>
<p>Seasonal = green in the rains, clearly more than in the dry season, and
not evergreen. With only two dates a deciduous tree and grass or a rain-fed
crop look much alike, so there are two filters:</p>
<ul>
<li><b>Sentinel-1 radar (VH) in the dry season</b>: it responds to branches
and trunks even without leaves. Needs a Planetary Computer key.</li>
<li><b>Canopy height</b> (WRI/Meta global map, 1 m): removes low
vegetation. It is a single snapshot from several years (mostly 2018 to
2020).</li>
</ul>
<p>What passes the filters is a <b>deciduous woody candidate</b>; the rest
is <b>seasonal, not confirmed</b>.</p>
<p><b>Tall / low</b>: with canopy height, evergreen broadleaf and deciduous
pixels are split into tall and low (6 m by default). Low does not mean
orchard: scrub and low forest are low too.</p>

<h3>Tab 4 · Report</h3>
<p>A PDF with paginated contents (summary, area, data, method with the
thresholds used, maps, areas, areas per group, histograms, quality,
limitations, citation and annexes) and the tables in Excel (.xlsx) or
GeoPackage. For areas per municipality or plot, choose a polygon layer and
the field. Everything goes to the <code>informe/</code> subfolder.</p>

<h3>Thresholds</h3>
<ul>
<li><b>Manual</b>: the ones you type. The defaults are a starting point,
<b>not calibrated</b> for any area.</li>
<li><b>Otsu</b>: one threshold per variable from its histogram in your
area. It assumes two groups; if nearly everything is one type the
threshold is meaningless (the log warns).</li>
<li><b>Metrics only</b>: no classes, only the rasters, so you decide.</li>
</ul>

<h3>Limitations</h3>
<ul>
<li>At 10 m a pixel mixes canopy and soil; scattered trees are hard to
see.</li>
<li>Sugar cane, irrigated sorghum and irrigated olive may come out as
evergreen.</li>
<li>Without field data the accuracy of the map is unknown.</li>
<li>The 20 m bands (B8A, B11) are brought to 10 m with bilinear
interpolation: NDMI and BSI are really 20 m.</li>
</ul>

<h3>Credits</h3>
<p>Daniel Ibarra-Marinas, Alejandro Fenollar-Rueda, Saida Lucero Contreras
Mata, María Cristina Nicolás Rodríguez and Jailene Marlen Jaramillo Pérez.<br>
Facultad de Ingeniería y Ciencias, Universidad Autónoma de Tamaulipas.</p>
<p>Data: contains modified Copernicus Sentinel data [year of the data],
served by Earth Search (Element 84) and Microsoft Planetary Computer.
Canopy height: Meta and World Resources Institute (2024), High Resolution
Canopy Height Maps.</p>
""",
}


class HomeTab(QWidget, Translatable):
    languageChanged = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        strip = QFrame()
        hl = QHBoxLayout(strip)
        hl.setContentsMargins(16, 10, 16, 10)
        for i, name in enumerate(("uat.png", "fic.png")):
            lab = QLabel()
            pm = QPixmap(os.path.join(PLUGIN_DIR, "logos", name))
            if not pm.isNull():
                lab.setPixmap(pm.scaledToHeight(
                    LOGO_HEIGHT, Qt.TransformationMode.SmoothTransformation))
            if i:
                hl.addSpacing(18)
            hl.addWidget(lab)
        hl.addStretch()
        art = QLabel()
        pm = QPixmap(os.path.join(PLUGIN_DIR, "art", "claudia_logo.png"))
        if not pm.isNull():
            art.setPixmap(pm.scaledToHeight(
                int(LOGO_HEIGHT * 1.5),
                Qt.TransformationMode.SmoothTransformation))
        hl.addWidget(art)
        lay.addWidget(strip)

        head = QHBoxLayout()
        tbox = QVBoxLayout()
        tbox.addWidget(QLabel("<span style='font-size:18pt; "
                              "font-weight:600'>CLAUDIA</span>"))
        self.subtitle = QLabel()
        self._t(self.subtitle.setText, "home.subtitle")
        self.version = QLabel()
        self._t(self.version.setText, "home.version", plugin_version())
        tbox.addWidget(self.subtitle)
        tbox.addWidget(self.version)
        head.addLayout(tbox)
        head.addStretch()
        self.lbl_lang = QLabel()
        self._t(self.lbl_lang.setText, "home.language")
        self.cb_lang = QComboBox()
        for code, name in i18n.LANGS.items():
            self.cb_lang.addItem(name, code)
        self.cb_lang.setCurrentIndex(self.cb_lang.findData(i18n.lang()))
        self.cb_lang.currentIndexChanged.connect(self._lang_changed)
        head.addWidget(self.lbl_lang)
        head.addWidget(self.cb_lang)
        lay.addLayout(head)

        self.text = QTextBrowser()
        self.text.setOpenExternalLinks(True)
        lay.addWidget(self.text, 1)
        self._retranslate_extra()

    def _lang_changed(self):
        code = self.cb_lang.currentData()
        i18n.set_lang(code)
        try:
            i18n.save_lang(code)
        except Exception as e:  # the choice still applies to this session
            from qgis.core import QgsMessageLog, Qgis
            QgsMessageLog.logMessage("Language not saved: %s" % e, "CLAUDIA",
                                     qenum(Qgis, "MessageLevel", "Warning"))
        self.languageChanged.emit(code)

    def _retranslate_extra(self):
        self.text.setHtml(HTML[i18n.lang()])
        idx = self.cb_lang.findData(i18n.lang())
        if idx != self.cb_lang.currentIndex():
            self.cb_lang.blockSignals(True)
            self.cb_lang.setCurrentIndex(idx)
            self.cb_lang.blockSignals(False)
