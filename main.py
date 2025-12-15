import sys
import sqlite3
import logging
import pandas as pd
import os
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QComboBox, QTableWidget, QTableWidgetItem, QFileDialog,
    QTextEdit, QLabel, QTabWidget, QMessageBox, QSplitter
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont
import matplotlib
matplotlib.use('Qt5Agg')
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("app.log", mode='a'),
        logging.StreamHandler()
    ]
)

class DatabaseManager:
    def __init__(self, db_name="rfm_data.db"):
        self.db_name = db_name
        self.conn = None
        self.cursor = None
        self.connect()

    def connect(self):
        self.conn = sqlite3.connect(self.db_name)
        self.cursor = self.conn.cursor()
        logging.info(f"Connected to database {self.db_name}")

    def create_table(self, table_name, df):
        df.to_sql(table_name, self.conn, if_exists='replace', index=False)
        self.conn.commit()
        logging.info(f"Table {table_name} created/updated")

    def get_table_names(self):
        self.cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = self.cursor.fetchall()
        return [table[0] for table in tables]

    def get_table_data(self, table_name):
        query = f"SELECT * FROM {table_name}"
        df = pd.read_sql_query(query, self.conn)
        return df

    def get_numeric_columns(self, table_name):
        df = self.get_table_data(table_name)
        return df.select_dtypes(include=['number']).columns.tolist()

    def get_date_columns(self, table_name):
        df = self.get_table_data(table_name)
        date_cols = []
        for col in df.columns:
            # Проверяем, может ли столбец быть преобразован в дату
            try:
                pd.to_datetime(df[col].head(100))  # Проверяем первые 100 строк
                date_cols.append(col)
            except:
                continue
        return date_cols

    def close(self):
        if self.conn:
            self.conn.close()
            logging.info("Database connection closed")

class LoggerWidget(QTextEdit):
    def __init__(self):
        super().__init__()
        self.setReadOnly(True)
        self.setFont(QFont("Courier", 10))

    def log_message(self, message):
        self.append(message)
        self.verticalScrollBar().setValue(self.verticalScrollBar().maximum())

class StatisticsTab(QWidget):
    def __init__(self, db_manager, logger_widget):
        super().__init__()
        self.db_manager = db_manager
        self.logger = logger_widget
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        # Выбор таблицы
        self.table_combo = QComboBox()
        self.table_combo.currentTextChanged.connect(self.load_table_data)
        layout.addWidget(QLabel("Выберите таблицу:"))
        layout.addWidget(self.table_combo)

        # Кнопка обновления списка таблиц
        self.refresh_btn = QPushButton("Обновить список таблиц")
        self.refresh_btn.clicked.connect(self.update_table_list)
        layout.addWidget(self.refresh_btn)

        # Таблица для отображения данных
        self.table_widget = QTableWidget()
        layout.addWidget(self.table_widget)

        # Кнопка для показа статистики
        self.stats_btn = QPushButton("Показать статистику")
        self.stats_btn.clicked.connect(self.show_statistics)
        layout.addWidget(self.stats_btn)

        # Поле для вывода статистики
        self.stats_text = QTextEdit()
        self.stats_text.setReadOnly(True)
        self.stats_text.setMaximumHeight(200)
        layout.addWidget(self.stats_text)

        self.setLayout(layout)
        self.update_table_list()

    def update_table_list(self):
        tables = self.db_manager.get_table_names()
        self.table_combo.clear()
        self.table_combo.addItems(tables)
        self.logger.log_message(f"Обновлен список таблиц: {tables}")

    def load_table_data(self, table_name):
        if not table_name:
            return
        df = self.db_manager.get_table_data(table_name)
        self.display_data(df)
        self.logger.log_message(f"Загружена таблица: {table_name}")

    def display_data(self, df):
        self.table_widget.setRowCount(df.shape[0])
        self.table_widget.setColumnCount(df.shape[1])
        self.table_widget.setHorizontalHeaderLabels(df.columns)

        for row in range(df.shape[0]):
            for col in range(df.shape[1]):
                item = QTableWidgetItem(str(df.iat[row, col]))
                self.table_widget.setItem(row, col, item)

    def show_statistics(self):
        table_name = self.table_combo.currentText()
        if not table_name:
            return
        
        df = self.db_manager.get_table_data(table_name)
        
        stats_text = f"Статистика по таблице: {table_name}\n"
        stats_text += "=" * 50 + "\n"
        stats_text += f"Всего строк: {len(df)}\n"
        stats_text += f"Всего столбцов: {len(df.columns)}\n\n"
        
        # Статистика по числовым столбцам
        numeric_cols = df.select_dtypes(include=['number']).columns
        if len(numeric_cols) > 0:
            stats_text += "Числовые столбцы:\n"
            for col in numeric_cols:
                stats_text += f"  {col}:\n"
                stats_text += f"    Мин: {df[col].min():.2f}\n"
                stats_text += f"    Макс: {df[col].max():.2f}\n"
                stats_text += f"    Среднее: {df[col].mean():.2f}\n"
                stats_text += f"    Медиана: {df[col].median():.2f}\n"
                stats_text += f"    Сумма: {df[col].sum():.2f}\n\n"
        
        self.stats_text.setText(stats_text)

class CorrelationTab(QWidget):
    def __init__(self, db_manager, logger_widget):
        super().__init__()
        self.db_manager = db_manager
        self.logger = logger_widget
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        # Выбор таблицы
        self.table_combo = QComboBox()
        self.table_combo.currentTextChanged.connect(self.update_columns)
        layout.addWidget(QLabel("Выберите таблицу:"))
        layout.addWidget(self.table_combo)

        # Выбор столбцов для корреляции (теперь несколько)
        self.x_column_combo = QComboBox()
        layout.addWidget(QLabel("Выберите первый столбец:"))
        layout.addWidget(self.x_column_combo)

        self.y_column_combo = QComboBox()
        layout.addWidget(QLabel("Выберите второй столбец:"))
        layout.addWidget(self.y_column_combo)

        # Кнопка расчета корреляции
        self.calc_btn = QPushButton("Рассчитать корреляцию")
        self.calc_btn.clicked.connect(self.calculate_correlation)
        layout.addWidget(self.calc_btn)

        # Кнопка для построения графика рассеяния
        self.scatter_btn = QPushButton("Построить график рассеяния")
        self.scatter_btn.clicked.connect(self.plot_scatter)
        layout.addWidget(self.scatter_btn)

        # Виджет для графика
        self.figure = Figure(figsize=(10, 6))
        self.canvas = FigureCanvas(self.figure)
        layout.addWidget(self.canvas)

        # Поле для вывода результата
        self.result_text = QTextEdit()
        self.result_text.setReadOnly(True)
        self.result_text.setMaximumHeight(100)
        layout.addWidget(self.result_text)

        self.setLayout(layout)
        self.update_table_list()

    def update_table_list(self):
        tables = self.db_manager.get_table_names()
        self.table_combo.clear()
        self.table_combo.addItems(tables)

    def update_columns(self, table_name):
        if not table_name:
            return
        numeric_cols = self.db_manager.get_numeric_columns(table_name)
        self.x_column_combo.clear()
        self.y_column_combo.clear()
        self.x_column_combo.addItems(numeric_cols)
        self.y_column_combo.addItems(numeric_cols)

    def calculate_correlation(self):
        table_name = self.table_combo.currentText()
        if not table_name:
            QMessageBox.warning(self, "Ошибка", "Выберите таблицу")
            return

        x_col = self.x_column_combo.currentText()
        y_col = self.y_column_combo.currentText()

        if not x_col or not y_col:
            QMessageBox.warning(self, "Ошибка", "Выберите оба столбца")
            return

        df = self.db_manager.get_table_data(table_name)
        
        try:
            correlation = df[x_col].corr(df[y_col])
            
            result_text = f"Корреляция между '{x_col}' и '{y_col}':\n"
            result_text += f"Коэффициент корреляции: {correlation:.4f}\n\n"
            
            if correlation > 0.7:
                result_text += "Сильная положительная корреляция\n"
            elif correlation > 0.3:
                result_text += "Умеренная положительная корреляция\n"
            elif correlation > -0.3:
                result_text += "Слабая или отсутствующая корреляция\n"
            elif correlation > -0.7:
                result_text += "Умеренная отрицательная корреляция\n"
            else:
                result_text += "Сильная отрицательная корреляция\n"
            
            self.result_text.setText(result_text)
            self.logger.log_message(f"Рассчитана корреляция для таблицы '{table_name}': {x_col} vs {y_col} = {correlation:.4f}")
            
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось рассчитать корреляцию: {str(e)}")

    def plot_scatter(self):
        table_name = self.table_combo.currentText()
        if not table_name:
            QMessageBox.warning(self, "Ошибка", "Выберите таблицу")
            return

        x_col = self.x_column_combo.currentText()
        y_col = self.y_column_combo.currentText()

        if not x_col or not y_col:
            QMessageBox.warning(self, "Ошибка", "Выберите оба столбца")
            return

        df = self.db_manager.get_table_data(table_name)
        
        try:
            # Очищаем предыдущий график
            self.figure.clear()
            ax = self.figure.add_subplot(111)
            
            # Строим график рассеяния
            ax.scatter(df[x_col], df[y_col], alpha=0.5)
            ax.set_xlabel(x_col)
            ax.set_ylabel(y_col)
            ax.set_title(f"График рассеяния: {x_col} vs {y_col}")
            ax.grid(True)
            
            # Добавляем линию тренда
            z = np.polyfit(df[x_col], df[y_col], 1)
            p = np.poly1d(z)
            ax.plot(df[x_col], p(df[x_col]), "r--", alpha=0.8)
            
            self.canvas.draw()
            self.logger.log_message(f"Построен график рассеяния для таблицы '{table_name}': {x_col} vs {y_col}")
            
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось построить график: {str(e)}")

class HeatmapTab(QWidget):
    def __init__(self, db_manager, logger_widget):
        super().__init__()
        self.db_manager = db_manager
        self.logger = logger_widget
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        # Выбор таблицы
        self.table_combo = QComboBox()
        self.table_combo.currentTextChanged.connect(self.update_columns)
        layout.addWidget(QLabel("Выберите таблицу:"))
        layout.addWidget(self.table_combo)

        # Выбор столбца для строк
        self.row_combo = QComboBox()
        layout.addWidget(QLabel("Выберите столбец для строк:"))
        layout.addWidget(self.row_combo)

        # Выбор столбца для столбцов
        self.column_combo = QComboBox()
        layout.addWidget(QLabel("Выберите столбец для столбцов:"))
        layout.addWidget(self.column_combo)

        # Выбор числового столбца для значений
        self.value_combo = QComboBox()
        layout.addWidget(QLabel("Выберите числовой столбец для значений:"))
        layout.addWidget(self.value_combo)

        # Кнопка построения тепловой карты
        self.plot_btn = QPushButton("Построить тепловую карту")
        self.plot_btn.clicked.connect(self.plot_heatmap)
        layout.addWidget(self.plot_btn)

        # Виджет для графика
        self.figure = Figure(figsize=(10, 8))
        self.canvas = FigureCanvas(self.figure)
        layout.addWidget(self.canvas)

        self.setLayout(layout)
        self.update_table_list()

    def update_table_list(self):
        tables = self.db_manager.get_table_names()
        self.table_combo.clear()
        self.table_combo.addItems(tables)

    def update_columns(self, table_name):
        if not table_name:
            return
        df = self.db_manager.get_table_data(table_name)
        all_columns = df.columns.tolist()
        numeric_columns = self.db_manager.get_numeric_columns(table_name)
        
        self.row_combo.clear()
        self.column_combo.clear()
        self.value_combo.clear()
        
        self.row_combo.addItems(all_columns)
        self.column_combo.addItems(all_columns)
        self.value_combo.addItems(numeric_columns)

    def plot_heatmap(self):
        table_name = self.table_combo.currentText()
        if not table_name:
            QMessageBox.warning(self, "Ошибка", "Выберите таблицу")
            return

        row_col = self.row_combo.currentText()
        column_col = self.column_combo.currentText()
        value_col = self.value_combo.currentText()

        if not row_col or not column_col or not value_col:
            QMessageBox.warning(self, "Ошибка", "Выберите все параметры")
            return

        df = self.db_manager.get_table_data(table_name)
        
        try:
            # Создаем сводную таблицу
            pivot_table = df.pivot_table(
                values=value_col,
                index=row_col,
                columns=column_col,
                aggfunc='sum'
            ).fillna(0)
            
            # Ограничиваем размер для лучшей визуализации
            if pivot_table.shape[0] > 50:
                pivot_table = pivot_table.head(50)
            if pivot_table.shape[1] > 50:
                pivot_table = pivot_table[pivot_table.columns[:50]]
            
            # Очищаем предыдущий график
            self.figure.clear()
            ax = self.figure.add_subplot(111)
            
            # Строим тепловую карту
            im = ax.imshow(pivot_table.values, cmap='viridis', aspect='auto')
            
            # Настраиваем оси
            ax.set_xticks(range(len(pivot_table.columns)))
            ax.set_yticks(range(len(pivot_table.index)))
            ax.set_xticklabels(pivot_table.columns, rotation=90, fontsize=8)
            ax.set_yticklabels(pivot_table.index, fontsize=8)
            
            # Добавляем цветовую шкалу
            self.figure.colorbar(im, ax=ax)
            
            ax.set_title(f"Тепловая карта: {value_col} по {row_col} и {column_col}")
            ax.set_xlabel(column_col)
            ax.set_ylabel(row_col)
            
            self.canvas.draw()
            self.logger.log_message(f"Построена тепловая карта для таблицы '{table_name}'")
            
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось построить тепловую карту: {str(e)}")

class LineChartTab(QWidget):
    def __init__(self, db_manager, logger_widget):
        super().__init__()
        self.db_manager = db_manager
        self.logger = logger_widget
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        # Выбор таблицы
        self.table_combo = QComboBox()
        self.table_combo.currentTextChanged.connect(self.update_columns)
        layout.addWidget(QLabel("Выберите таблицу:"))
        layout.addWidget(self.table_combo)

        # Выбор столбца для оси X (можно выбрать дату или другой столбец)
        self.x_axis_combo = QComboBox()
        layout.addWidget(QLabel("Выберите столбец для оси X:"))
        layout.addWidget(self.x_axis_combo)

        # Выбор числового столбца для оси Y
        self.y_axis_combo = QComboBox()
        layout.addWidget(QLabel("Выберите числовой столбец для оси Y:"))
        layout.addWidget(self.y_axis_combo)

        # Кнопка построения линейного графика
        self.plot_btn = QPushButton("Построить линейный график")
        self.plot_btn.clicked.connect(self.plot_line_chart)
        layout.addWidget(self.plot_btn)

        # Виджет для графика
        self.figure = Figure(figsize=(10, 6))
        self.canvas = FigureCanvas(self.figure)
        layout.addWidget(self.canvas)

        self.setLayout(layout)
        self.update_table_list()

    def update_table_list(self):
        tables = self.db_manager.get_table_names()
        self.table_combo.clear()
        self.table_combo.addItems(tables)

    def update_columns(self, table_name):
        if not table_name:
            return
        df = self.db_manager.get_table_data(table_name)
        all_columns = df.columns.tolist()
        numeric_columns = self.db_manager.get_numeric_columns(table_name)
        
        self.x_axis_combo.clear()
        self.y_axis_combo.clear()
        
        self.x_axis_combo.addItems(all_columns)
        self.y_axis_combo.addItems(numeric_columns)

    def plot_line_chart(self):
        table_name = self.table_combo.currentText()
        if not table_name:
            QMessageBox.warning(self, "Ошибка", "Выберите таблицу")
            return

        x_col = self.x_axis_combo.currentText()
        y_col = self.y_axis_combo.currentText()

        if not x_col or not y_col:
            QMessageBox.warning(self, "Ошибка", "Выберите оба столбца")
            return

        df = self.db_manager.get_table_data(table_name)
        
        try:
            # Пробуем преобразовать данные по оси X в числовой формат если это не дата
            try:
                if not pd.api.types.is_numeric_dtype(df[x_col]):
                    # Пробуем преобразовать в дату
                    df[x_col] = pd.to_datetime(df[x_col], errors='coerce')
                    # Если не удалось, создаем индекс
                    if df[x_col].isna().all():
                        df[x_col] = range(len(df))
            except:
                df[x_col] = range(len(df))
            
            # Сортируем по оси X
            df_sorted = df.sort_values(by=x_col).dropna(subset=[x_col, y_col])
            
            if len(df_sorted) == 0:
                QMessageBox.warning(self, "Ошибка", "Нет данных для построения графика")
                return
            
            # Очищаем предыдущий график
            self.figure.clear()
            ax = self.figure.add_subplot(111)
            
            # Строим линейный график
            ax.plot(df_sorted[x_col], df_sorted[y_col], marker='o', linestyle='-', linewidth=2, markersize=4)
            
            ax.set_xlabel(x_col)
            ax.set_ylabel(y_col)
            ax.set_title(f"Линейный график: {y_col} по {x_col}")
            ax.grid(True, alpha=0.3)
            
            # Форматируем ось X если это дата
            if pd.api.types.is_datetime64_any_dtype(df_sorted[x_col]):
                ax.xaxis.set_tick_params(rotation=45)
                self.figure.autofmt_xdate()
            
            self.canvas.draw()
            self.logger.log_message(f"Построен линейный график для таблицы '{table_name}': {y_col} по {x_col}")
            
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось построить график: {str(e)}")

class LogTab(QWidget):
    def __init__(self, logger_widget):
        super().__init__()
        self.logger_widget = logger_widget
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.addWidget(QLabel("Лог действий:"))
        layout.addWidget(self.logger_widget)
        
        # Кнопки для управления логом
        btn_layout = QHBoxLayout()
        clear_btn = QPushButton("Очистить лог")
        clear_btn.clicked.connect(self.clear_log)
        btn_layout.addWidget(clear_btn)
        
        save_btn = QPushButton("Сохранить лог в файл")
        save_btn.clicked.connect(self.save_log)
        btn_layout.addWidget(save_btn)
        
        layout.addLayout(btn_layout)
        self.setLayout(layout)

    def clear_log(self):
        self.logger_widget.clear()
        self.logger_widget.log_message("Лог очищен")

    def save_log(self):
        file_path, _ = QFileDialog.getSaveFileName(self, "Сохранить лог", "", "Text Files (*.txt)")
        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(self.logger_widget.toPlainText())
                self.logger_widget.log_message(f"Лог сохранен в файл: {file_path}")
            except Exception as e:
                QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить лог: {str(e)}")

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.db_manager = DatabaseManager()
        self.logger_widget = LoggerWidget()
        self.init_ui()
        self.load_initial_data()
        logging.info("Приложение запущено")

    def init_ui(self):
        self.setWindowTitle("RFM Data Analyzer")
        self.setGeometry(100, 100, 1200, 800)

        # Создаем вкладки
        self.tabs = QTabWidget()

        self.statistics_tab = StatisticsTab(self.db_manager, self.logger_widget)
        self.correlation_tab = CorrelationTab(self.db_manager, self.logger_widget)
        self.heatmap_tab = HeatmapTab(self.db_manager, self.logger_widget)
        self.line_chart_tab = LineChartTab(self.db_manager, self.logger_widget)
        self.log_tab = LogTab(self.logger_widget)

        self.tabs.addTab(self.statistics_tab, "Статистика")
        self.tabs.addTab(self.correlation_tab, "Корреляция")
        self.tabs.addTab(self.heatmap_tab, "Тепловая карта")
        self.tabs.addTab(self.line_chart_tab, "Линейный график")
        self.tabs.addTab(self.log_tab, "Лог действий")

        # Панель инструментов
        toolbar = self.addToolBar("Панель инструментов")
        
        load_action = toolbar.addAction("📂 Загрузить CSV")
        load_action.triggered.connect(self.load_csv)
        
        load_folder_action = toolbar.addAction("📁 Загрузить папку")
        load_folder_action.triggered.connect(self.load_folder)
        
        reload_action = toolbar.addAction("🔄 Обновить все")
        reload_action.triggered.connect(self.reload_all)

        # Устанавливаем центральный виджет
        central_widget = QWidget()
        layout = QVBoxLayout()
        layout.addWidget(self.tabs)
        central_widget.setLayout(layout)
        self.setCentralWidget(central_widget)

    def load_initial_data(self):
        """Загружает все CSV файлы из текущей директории при запуске"""
        try:
            import glob
            
            # Ищем CSV файлы
            csv_files = glob.glob('*.csv')
            
            if not csv_files:
                # Попробуем найти файлы с разными регистрами
                csv_files = [f for f in os.listdir('.') if f.lower().endswith('.csv')]
            
            if not csv_files:
                self.logger_widget.log_message("CSV файлы не найдены в текущей директории")
                return
            
            self.logger_widget.log_message(f"Найдено {len(csv_files)} CSV файлов:")
            
            for csv_file in csv_files:
                try:
                    # Пробуем разные кодировки
                    for encoding in ['utf-8', 'cp1251', 'windows-1251', 'latin-1']:
                        try:
                            df = pd.read_csv(csv_file, encoding=encoding)
                            break
                        except UnicodeDecodeError:
                            continue
                    else:
                        self.logger_widget.log_message(f"✗ Не удалось определить кодировку файла {csv_file}")
                        continue
                    
                    table_name = os.path.splitext(csv_file)[0]
                    
                    # Загружаем в базу данных
                    self.db_manager.create_table(table_name, df)
                    
                    self.logger_widget.log_message(f"✓ Загружен: {csv_file} -> '{table_name}' ({len(df)} строк)")
                    
                except Exception as e:
                    self.logger_widget.log_message(f"✗ Ошибка загрузки {csv_file}: {str(e)}")
            
            # Обновляем списки таблиц
            self.update_all_tabs()
            self.logger_widget.log_message("Все CSV файлы загружены!")
            
        except Exception as e:
            self.logger_widget.log_message(f"Ошибка при загрузке начальных данных: {str(e)}")

    def load_csv(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Выберите CSV файл", "", "CSV Files (*.csv)")
        if file_path:
            try:
                # Пробуем разные кодировки
                for encoding in ['utf-8', 'cp1251', 'windows-1251', 'latin-1']:
                    try:
                        df = pd.read_csv(file_path, encoding=encoding)
                        break
                    except UnicodeDecodeError:
                        continue
                else:
                    QMessageBox.critical(self, "Ошибка", "Не удалось определить кодировку файла")
                    return
                
                table_name = os.path.basename(file_path).split('.')[0]
                self.db_manager.create_table(table_name, df)
                self.logger_widget.log_message(f"Загружен CSV файл: {file_path} как таблица '{table_name}'")
                # Обновляем списки таблиц во всех вкладках
                self.update_all_tabs()
            except Exception as e:
                QMessageBox.critical(self, "Ошибка", f"Не удалось загрузить файл: {str(e)}")

    def load_folder(self):
        folder_path = QFileDialog.getExistingDirectory(self, "Выберите папку с CSV файлами")
        if folder_path:
            try:
                # Меняем рабочую директорию
                original_dir = os.getcwd()
                os.chdir(folder_path)
                
                # Ищем CSV файлы
                import glob
                csv_files = glob.glob('*.csv')
                
                if not csv_files:
                    QMessageBox.information(self, "Информация", "В выбранной папке нет CSV файлов")
                    os.chdir(original_dir)
                    return
                
                self.logger_widget.log_message(f"Загрузка из папки: {folder_path}")
                self.logger_widget.log_message(f"Найдено {len(csv_files)} CSV файлов")
                
                loaded_count = 0
                for csv_file in csv_files:
                    try:
                        # Пробуем разные кодировки
                        for encoding in ['utf-8', 'cp1251', 'windows-1251', 'latin-1']:
                            try:
                                df = pd.read_csv(csv_file, encoding=encoding)
                                break
                            except UnicodeDecodeError:
                                continue
                        else:
                            self.logger_widget.log_message(f"✗ Не удалось определить кодировку файла {csv_file}")
                            continue
                        
                        table_name = os.path.splitext(csv_file)[0]
                        self.db_manager.create_table(table_name, df)
                        loaded_count += 1
                        self.logger_widget.log_message(f"✓ Загружен: {csv_file}")
                        
                    except Exception as e:
                        self.logger_widget.log_message(f"✗ Ошибка загрузки {csv_file}: {str(e)}")
                
                # Возвращаемся обратно
                os.chdir(original_dir)
                
                # Обновляем списки таблиц
                self.update_all_tabs()
                self.logger_widget.log_message(f"Загружено {loaded_count} из {len(csv_files)} файлов")
                
            except Exception as e:
                QMessageBox.critical(self, "Ошибка", f"Не удалось загрузить файлы: {str(e)}")

    def reload_all(self):
        """Обновляет все списки таблиц"""
        self.update_all_tabs()
        self.logger_widget.log_message("Обновлены все списки таблиц")

    def update_all_tabs(self):
        # Обновляем списки таблиц во всех вкладках
        self.statistics_tab.update_table_list()
        self.correlation_tab.update_table_list()
        self.heatmap_tab.update_table_list()
        self.line_chart_tab.update_table_list()

    def closeEvent(self, event):
        self.db_manager.close()
        logging.info("Приложение закрыто")
        event.accept()

def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    # Добавим numpy для графиков
    try:
        import numpy as np
    except ImportError:
        print("Установите numpy для построения графиков:")
        print("py -m pip install numpy")
        sys.exit(1)
    
    main()