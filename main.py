import sys
import json
import cv2
import numpy as np
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QPushButton, QLabel, QComboBox, QCheckBox)
from PyQt5.QtCore import Qt, QUrl, QMimeData, QPoint, QTimer, pyqtSignal
from PyQt5.QtGui import QDrag, QPainter, QColor, QFont, QPixmap, QImage
from PyQt5.QtWebEngineWidgets import QWebEngineView

try:
    import mediapipe as mp

    MEDIAPIPE_AVAILABLE = True
except Exception as e:
    print(f"MediaPipe yüklenemedi: {e}")
    MEDIAPIPE_AVAILABLE = False


class CameraWidget(QLabel):
    hand_position_changed = pyqtSignal(int, int, bool)  # x, y, is_pinching

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(320, 240)
        self.setStyleSheet("""
            QLabel {
                border: 3px solid #2C3E50;
                border-radius: 10px;
                background-color: black;
            }
        """)

        self.mediapipe_ok = False

        # MediaPipe el algılama
        if MEDIAPIPE_AVAILABLE:
            try:
                self.mp_hands = mp.solutions.hands
                self.mp_draw = mp.solutions.drawing_utils
                self.hands = self.mp_hands.Hands(
                    static_image_mode=False,
                    max_num_hands=1,
                    min_detection_confidence=0.7,
                    min_tracking_confidence=0.7
                )
                self.mediapipe_ok = True
                print("✅ MediaPipe başarıyla yüklendi!")
            except Exception as e:
                print(f"❌ MediaPipe başlatılamadı: {e}")
                self.mediapipe_ok = False

        # Kamera
        self.cap = None
        try:
            self.cap = cv2.VideoCapture(0)
            if not self.cap.isOpened():
                print("❌ Kamera açılamadı!")
                self.show_error_message("Kamera bulunamadı")
            else:
                print("✅ Kamera başarıyla açıldı!")
        except Exception as e:
            print(f"❌ Kamera hatası: {e}")
            self.show_error_message(f"Kamera hatası: {e}")

        self.timer = QTimer()
        self.timer.timeout.connect(self.update_frame)
        self.timer.start(30)

        self.is_pinching = False
        self.prev_pinching = False

    def show_error_message(self, message):
        self.setText(f"⚠️\n{message}")
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet("""
            QLabel {
                border: 3px solid #E74C3C;
                border-radius: 10px;
                background-color: #2C3E50;
                color: white;
                font-size: 14px;
            }
        """)

    def update_frame(self):
        if not self.cap or not self.cap.isOpened():
            return

        ret, frame = self.cap.read()
        if not ret:
            return

        frame = cv2.flip(frame, 1)
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, c = rgb_frame.shape

        # El algılama (sadece MediaPipe varsa)
        if self.mediapipe_ok:
            try:
                results = self.hands.process(rgb_frame)

                if results.multi_hand_landmarks:
                    for hand_landmarks in results.multi_hand_landmarks:
                        # El çiz
                        self.mp_draw.draw_landmarks(
                            rgb_frame, hand_landmarks, self.mp_hands.HAND_CONNECTIONS)

                        # Başparmak ve işaret parmağı uçları
                        thumb_tip = hand_landmarks.landmark[4]
                        index_tip = hand_landmarks.landmark[8]

                        thumb_x = int(thumb_tip.x * w)
                        thumb_y = int(thumb_tip.y * h)
                        index_x = int(index_tip.x * w)
                        index_y = int(index_tip.y * h)

                        # Parmaklar arası mesafe
                        distance = np.sqrt((thumb_x - index_x) ** 2 + (thumb_y - index_y) ** 2)

                        # Pinch hareketi kontrolü
                        self.is_pinching = distance < 40

                        # İşaret parmağı pozisyonu
                        screen_x = int(index_tip.x * self.width())
                        screen_y = int(index_tip.y * self.height())

                        # Görsel feedback
                        if self.is_pinching:
                            cv2.circle(rgb_frame, (index_x, index_y), 15, (0, 255, 0), -1)
                            cv2.line(rgb_frame, (thumb_x, thumb_y), (index_x, index_y), (0, 255, 0), 3)
                            cv2.putText(rgb_frame, "TUTTU!", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
                        else:
                            cv2.circle(rgb_frame, (index_x, index_y), 10, (255, 0, 0), 2)

                        # Sinyal gönder
                        self.hand_position_changed.emit(screen_x, screen_y, self.is_pinching)
            except Exception as e:
                print(f"El algılama hatası: {e}")
        else:
            # MediaPipe yoksa uyarı göster
            cv2.putText(rgb_frame, "MediaPipe yuklenemedi", (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
            cv2.putText(rgb_frame, "Fare ile kullanin", (10, 60),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

        # QLabel'a göster
        h, w, c = rgb_frame.shape
        bytes_per_line = 3 * w
        qt_image = QImage(rgb_frame.data, w, h, bytes_per_line, QImage.Format_RGB888)
        self.setPixmap(QPixmap.fromImage(qt_image).scaled(
            self.width(), self.height(), Qt.KeepAspectRatio))

    def closeEvent(self, event):
        if self.cap:
            self.cap.release()
        super().closeEvent(event)


class WeatherIcon(QLabel):
    def __init__(self, weather_type, parent=None):
        super().__init__(parent)
        self.weather_type = weather_type
        self.setFixedSize(70, 70)
        self.setAlignment(Qt.AlignCenter)

        weather_styles = {
            '☀️ Güneşli': ('☀️', '#FFD700', '#FFF8DC'),
            '🌧️ Yağmurlu': ('🌧️', '#4682B4', '#E0F4FF'),
            '❄️ Karlı': ('❄️', '#87CEEB', '#F0F8FF'),
            '⛅ Parçalı Bulutlu': ('⛅', '#B0C4DE', '#F5F5F5'),
            '🌩️ Fırtınalı': ('🌩️', '#696969', '#DCDCDC'),
            '🌫️ Sisli': ('🌫️', '#A9A9A9', '#F0F0F0')
        }

        icon, bg_color, border_color = weather_styles[weather_type]

        self.setText(icon)
        self.base_style = f"""
            QLabel {{
                background-color: {bg_color};
                border: 3px solid {border_color};
                border-radius: 10px;
                font-size: 35px;
                padding: 5px;
            }}
            QLabel:hover {{
                border: 3px solid #FF6347;
                background-color: {border_color};
            }}
        """
        self.setStyleSheet(self.base_style)

        self.setCursor(Qt.OpenHandCursor)
        self.is_selected = False

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            # Hem sürükle-bırak hem de seçim için
            parent = self.parent()
            while parent and not isinstance(parent, TurkiyeHaritasiApp):
                parent = parent.parent()

            if parent:
                parent.select_weather_for_hand(self.weather_type)

            # Drag başlat
            self.setCursor(Qt.ClosedHandCursor)
            drag = QDrag(self)
            mime_data = QMimeData()
            mime_data.setText(self.weather_type)
            drag.setMimeData(mime_data)

            pixmap = QPixmap(self.size())
            self.render(pixmap)
            drag.setPixmap(pixmap)
            drag.setHotSpot(event.pos())

            drag.exec_(Qt.CopyAction)
            self.setCursor(Qt.OpenHandCursor)

    def set_selected(self, selected):
        self.is_selected = selected
        if selected:
            self.setStyleSheet(self.base_style + """
                QLabel { border: 4px solid #FF6347 !important; }
            """)
        else:
            self.setStyleSheet(self.base_style)


class TurkiyeHaritasiApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.weather_data = {}
        self.selected_weather = None
        self.weather_icons = {}
        self.hand_mode_enabled = True
        self.is_grabbing = False
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle('🇹🇷 Türkiye Hava Durumu Haritası - El Hareketli Kontrol')
        self.setGeometry(50, 50, 1600, 900)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)

        # Sol panel
        left_panel = QWidget()
        left_panel.setMaximumWidth(300)
        left_layout = QVBoxLayout(left_panel)

        # Kamera widget
        cam_title = QLabel('📷 Kamera (El Hareketi)')
        cam_title.setStyleSheet("""
            QLabel {
                font-size: 13px;
                font-weight: bold;
                padding: 5px;
                background-color: #34495E;
                color: white;
                border-radius: 3px;
            }
        """)
        left_layout.addWidget(cam_title)

        self.camera_widget = CameraWidget()
        self.camera_widget.hand_position_changed.connect(self.handle_hand_gesture)
        left_layout.addWidget(self.camera_widget)

        # El modu toggle
        self.hand_mode_check = QCheckBox('✋ El Modu Aktif')
        self.hand_mode_check.setChecked(True)
        self.hand_mode_check.stateChanged.connect(self.toggle_hand_mode)
        self.hand_mode_check.setStyleSheet("""
            QCheckBox {
                font-size: 14px;
                font-weight: bold;
                padding: 5px;
            }
        """)
        left_layout.addWidget(self.hand_mode_check)

        # Durum göstergesi
        self.status_label = QLabel('👆 Hava durumu seçin ve parmakları birleştirin')
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet("""
            QLabel {
                background-color: #3498DB;
                color: white;
                padding: 8px;
                border-radius: 5px;
                font-size: 11px;
            }
        """)
        left_layout.addWidget(self.status_label)

        # Hava durumu başlığı
        title = QLabel('🌍 Hava Durumu Simgeleri')
        title.setStyleSheet("""
            QLabel {
                font-size: 15px;
                font-weight: bold;
                padding: 10px;
                background-color: #2C3E50;
                color: white;
                border-radius: 5px;
            }
        """)
        left_layout.addWidget(title)

        # Hava durumu simgeleri
        weather_types = ['☀️ Güneşli', '🌧️ Yağmurlu', '❄️ Karlı',
                         '⛅ Parçalı Bulutlu', '🌩️ Fırtınalı', '🌫️ Sisli']

        for weather in weather_types:
            icon = WeatherIcon(weather, self)
            self.weather_icons[weather] = icon
            left_layout.addWidget(icon)

        left_layout.addStretch()

        # Temizle butonu
        clear_btn = QPushButton('🗑️ Tümünü Temizle')
        clear_btn.setStyleSheet("""
            QPushButton {
                background-color: #E74C3C;
                color: white;
                border: none;
                padding: 10px;
                font-size: 14px;
                font-weight: bold;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #C0392B;
            }
        """)
        clear_btn.clicked.connect(self.clear_all_weather)
        left_layout.addWidget(clear_btn)

        # Sağ panel - Harita
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)

        self.web_view = QWebEngineView()
        self.web_view.setAcceptDrops(True)
        right_layout.addWidget(self.web_view)

        main_layout.addWidget(left_panel)
        main_layout.addWidget(right_panel, stretch=1)

        self.load_map()

    def toggle_hand_mode(self, state):
        self.hand_mode_enabled = state == Qt.Checked

    def select_weather_for_hand(self, weather_type):
        # Tüm iconları deselect
        for icon in self.weather_icons.values():
            icon.set_selected(False)

        # Seçili olanı işaretle
        self.selected_weather = weather_type
        self.weather_icons[weather_type].set_selected(True)

        if self.hand_mode_enabled:
            self.status_label.setText(f'✅ Seçili: {weather_type}\n👉 Parmakları birleştirip sürükleyin')
            self.status_label.setStyleSheet("""
                QLabel {
                    background-color: #27AE60;
                    color: white;
                    padding: 8px;
                    border-radius: 5px;
                    font-size: 11px;
                }
            """)

    def handle_hand_gesture(self, x, y, is_pinching):
        if not self.hand_mode_enabled or not self.selected_weather:
            return

        # Pinch hareketi ile bırakma
        if is_pinching and not self.is_grabbing:
            self.is_grabbing = True
            self.status_label.setText(f'✊ Tutuyorsunuz: {self.selected_weather}')
            self.status_label.setStyleSheet("""
                QLabel {
                    background-color: #F39C12;
                    color: white;
                    padding: 8px;
                    border-radius: 5px;
                    font-size: 11px;
                }
            """)
        elif not is_pinching and self.is_grabbing:
            self.is_grabbing = False
            # Haritaya bırak
            self.drop_weather_on_map(x, y)
            self.status_label.setText(f'✅ Bırakıldı!\n👆 Başka hava durumu seçebilirsiniz')
            self.status_label.setStyleSheet("""
                QLabel {
                    background-color: #3498DB;
                    color: white;
                    padding: 8px;
                    border-radius: 5px;
                    font-size: 11px;
                }
            """)

    def drop_weather_on_map(self, x, y):
        if not self.selected_weather:
            return

        weather_icon = self.selected_weather.split()[0]

        # Web view koordinatlarına göre ayarla
        web_rect = self.web_view.geometry()
        relative_x = (x / self.camera_widget.width()) * web_rect.width()
        relative_y = (y / self.camera_widget.height()) * web_rect.height()

        js_code = f"""
        (function() {{
            var containerPoint = [{relative_x}, {relative_y}];
            var point = map.containerPointToLatLng(containerPoint);

            var closestCity = null;
            var minDistance = Infinity;

            for (var city in cities) {{
                var cityLatLng = L.latLng(cities[city]);
                var distance = point.distanceTo(cityLatLng);
                if (distance < minDistance) {{
                    minDistance = distance;
                    closestCity = city;
                }}
            }}

            if (minDistance < 150000 && closestCity) {{
                updateWeather(closestCity, '{weather_icon}');
                return closestCity;
            }}
            return null;
        }})();
        """

        self.web_view.page().runJavaScript(js_code)

    def load_map(self):
        # Türkiye'nin tüm 81 ili
        cities = {
            'Adana': [37.0000, 35.3213],
            'Adıyaman': [37.7648, 38.2786],
            'Afyonkarahisar': [38.7507, 30.5567],
            'Ağrı': [39.7191, 43.0503],
            'Aksaray': [38.3687, 34.0370],
            'Amasya': [40.6499, 35.8353],
            'Ankara': [39.9334, 32.8597],
            'Antalya': [36.8969, 30.7133],
            'Ardahan': [41.1105, 42.7022],
            'Artvin': [41.1828, 41.8183],
            'Aydın': [37.8560, 27.8416],
            'Balıkesir': [39.6484, 27.8826],
            'Bartın': [41.5811, 32.3373],
            'Batman': [37.8812, 41.1351],
            'Bayburt': [40.2552, 40.2249],
            'Bilecik': [40.0567, 30.0665],
            'Bingöl': [39.0626, 40.7696],
            'Bitlis': [38.3938, 42.1232],
            'Bolu': [40.5760, 31.5788],
            'Burdur': [37.4613, 30.0665],
            'Bursa': [40.1826, 29.0665],
            'Çanakkale': [40.1553, 26.4142],
            'Çankırı': [40.6013, 33.6134],
            'Çorum': [40.5506, 34.9556],
            'Denizli': [37.7765, 29.0864],
            'Diyarbakır': [37.9144, 40.2306],
            'Düzce': [40.8438, 31.1565],
            'Edirne': [41.6771, 26.5557],
            'Elazığ': [38.6810, 39.2264],
            'Erzincan': [39.7500, 39.5000],
            'Erzurum': [39.9000, 41.2700],
            'Eskişehir': [39.7767, 30.5206],
            'Gaziantep': [37.0662, 37.3833],
            'Giresun': [40.9128, 38.3895],
            'Gümüşhane': [40.4386, 39.5086],
            'Hakkari': [37.5833, 43.7408],
            'Hatay': [36.4018, 36.3498],
            'Iğdır': [39.8880, 44.0048],
            'Isparta': [37.7648, 30.5566],
            'İstanbul': [41.0082, 28.9784],
            'İzmir': [38.4237, 27.1428],
            'Kahramanmaraş': [37.5858, 36.9371],
            'Karabük': [41.2061, 32.6204],
            'Karaman': [37.1759, 33.2287],
            'Kars': [40.6167, 43.1000],
            'Kastamonu': [41.3887, 33.7827],
            'Kayseri': [38.7312, 35.4787],
            'Kilis': [36.7184, 37.1212],
            'Kırıkkale': [39.8468, 33.5153],
            'Kırklareli': [41.7333, 27.2167],
            'Kırşehir': [39.1425, 34.1709],
            'Kocaeli': [40.8533, 29.8815],
            'Konya': [37.8667, 32.4833],
            'Kütahya': [39.4167, 29.9833],
            'Malatya': [38.3552, 38.3095],
            'Manisa': [38.6191, 27.4289],
            'Mardin': [37.3212, 40.7245],
            'Mersin': [36.8121, 34.6415],
            'Muğla': [37.2153, 28.3636],
            'Muş': [38.9462, 41.7539],
            'Nevşehir': [38.6939, 34.6857],
            'Niğde': [37.9667, 34.6833],
            'Ordu': [40.9839, 37.8764],
            'Osmaniye': [37.2130, 36.1763],
            'Rize': [41.0201, 40.5234],
            'Sakarya': [40.7569, 30.3783],
            'Samsun': [41.2867, 36.3300],
            'Şanlıurfa': [37.1591, 38.7969],
            'Siirt': [37.9333, 41.9500],
            'Sinop': [42.0231, 35.1531],
            'Şırnak': [37.4187, 42.4918],
            'Sivas': [39.7477, 37.0179],
            'Tekirdağ': [40.9833, 27.5167],
            'Tokat': [40.3167, 36.5500],
            'Trabzon': [41.0027, 39.7168],
            'Tunceli': [39.3074, 39.4388],
            'Uşak': [38.6823, 29.4082],
            'Van': [38.4941, 43.4008],
            'Yalova': [40.6500, 29.2667],
            'Yozgat': [39.8181, 34.8147],
            'Zonguldak': [41.4564, 31.7987]
        }

        cities_json = json.dumps(cities)

        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
            <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
            <style>
                body {{ margin: 0; padding: 0; }}
                #map {{ width: 100%; height: 100vh; }}
                .city-marker {{
                    background: white;
                    border: 2px solid #2C3E50;
                    border-radius: 50%;
                    width: 50px;
                    height: 50px;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    font-size: 30px;
                    box-shadow: 0 2px 10px rgba(0,0,0,0.3);
                    cursor: pointer;
                }}
                .city-label {{
                    background: rgba(44, 62, 80, 0.9);
                    color: white;
                    padding: 3px 6px;
                    border-radius: 3px;
                    font-size: 10px;
                    font-weight: bold;
                    white-space: nowrap;
                }}
            </style>
        </head>
        <body>
            <div id="map"></div>
            <script>
                var map = L.map('map').setView([39.0, 35.0], 6);

                L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
                    attribution: '© OpenStreetMap contributors',
                    maxZoom: 18
                }}).addTo(map);

                var cities = {cities_json};
                var markers = {{}};

                for (var city in cities) {{
                    var marker = L.marker(cities[city], {{
                        icon: L.divIcon({{
                            className: 'custom-div-icon',
                            html: "<div class='city-label'>" + city + "</div>",
                            iconSize: [50, 25],
                            iconAnchor: [25, 12]
                        }}),
                        city: city
                    }}).addTo(map);

                    markers[city] = marker;
                }}

                function updateWeather(city, weatherIcon) {{
                    if (markers[city]) {{
                        markers[city].setIcon(L.divIcon({{
                            className: 'custom-div-icon',
                            html: "<div class='city-marker'>" + weatherIcon + "</div><div class='city-label' style='margin-top: 5px; text-align: center;'>" + city + "</div>",
                            iconSize: [50, 70],
                            iconAnchor: [25, 35]
                        }}));
                    }}
                }}

                function clearWeather(city) {{
                    if (markers[city]) {{
                        markers[city].setIcon(L.divIcon({{
                            className: 'custom-div-icon',
                            html: "<div class='city-label'>" + city + "</div>",
                            iconSize: [50, 25],
                            iconAnchor: [25, 12]
                        }}));
                    }}
                }}

                function clearAllWeather() {{
                    for (var city in markers) {{
                        clearWeather(city);
                    }}
                }}
            </script>
        </body>
        </html>
        """

        self.web_view.setHtml(html_content)
        self.web_view.dragEnterEvent = self.drag_enter_event
        self.web_view.dropEvent = self.drop_event

    def drag_enter_event(self, event):
        if event.mimeData().hasText():
            event.acceptProposedAction()

    def drop_event(self, event):
        weather_type = event.mimeData().text()
        weather_icon = weather_type.split()[0]

        pos = event.pos()

        js_code = f"""
        (function() {{
            var point = map.containerPointToLatLng([{pos.x()}, {pos.y()}]);

            var closestCity = null;
            var minDistance = Infinity;

            for (var city in cities) {{
                var cityLatLng = L.latLng(cities[city]);
                var distance = point.distanceTo(cityLatLng);
                if (distance < minDistance) {{
                    minDistance = distance;
                    closestCity = city;
                }}
            }}

            if (minDistance < 150000 && closestCity) {{
                updateWeather(closestCity, '{weather_icon}');
            }}
        }})();
        """

        self.web_view.page().runJavaScript(js_code)
        event.acceptProposedAction()

    def clear_all_weather(self):
        self.weather_data.clear()
        self.selected_weather = None
        for icon in self.weather_icons.values():
            icon.set_selected(False)
        self.web_view.page().runJavaScript("clearAllWeather()")
        self.status_label.setText('✅ Temizlendi! Yeni hava durumu seçin')
        self.status_label.setStyleSheet("""
            QLabel {
                background-color: #3498DB;
                color: white;
                padding: 8px;
                border-radius: 5px;
                font-size: 11px;
            }
        """)


def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')

    print("=" * 50)
    print("🇹🇷 Türkiye Hava Durumu Haritası")
    print("=" * 50)
    print(f"MediaPipe: {'✅ Yüklendi' if MEDIAPIPE_AVAILABLE else '❌ Yüklenemedi'}")
    print("=" * 50)

    window = TurkiyeHaritasiApp()
    window.show()
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()