import pandas as pd
import sqlite3
import os

def load_csv_to_db(csv_file_path, table_name, db_name="rfm_data.db"):
    """
    Загружает CSV файл в базу данных SQLite
    """
    try:
        # Читаем CSV файл
        # Указываем кодировку и разделитель для русских CSV
        df = pd.read_csv(csv_file_path, encoding='utf-8')
        
        # Подключаемся к БД
        conn = sqlite3.connect(db_name)
        
        # Загружаем данные в таблицу
        df.to_sql(table_name, conn, if_exists='replace', index=False)
        
        print(f"Таблица '{table_name}' успешно загружена ({len(df)} строк)")
        return True
        
    except Exception as e:
        print(f"Ошибка при загрузке файла {csv_file_path}: {e}")
        return False
    finally:
        if 'conn' in locals():
            conn.close()

def load_all_csv_files(folder_path="."):
    """
    Загружает все CSV файлы из папки
    """
    csv_files = [f for f in os.listdir(folder_path) if f.endswith('.csv')]
    
    print(f"Найдено {len(csv_files)} CSV файлов:")
    for file in csv_files:
        print(f"  - {file}")
    
    loaded_count = 0
    for csv_file in csv_files:
        table_name = csv_file.replace('.csv', '')
        if load_csv_to_db(csv_file, table_name):
            loaded_count += 1
    
    print(f"\nЗагружено {loaded_count} из {len(csv_files)} таблиц")

if __name__ == "__main__":
    # Загружаем все CSV файлы из текущей директории
    load_all_csv_files()
    
    # Проверяем содержимое БД
    conn = sqlite3.connect("rfm_data.db")
    cursor = conn.cursor()
    
    # Получаем список всех таблиц
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = cursor.fetchall()
    
    print("\nТаблицы в базе данных:")
    for table in tables:
        cursor.execute(f"SELECT COUNT(*) FROM {table[0]}")
        count = cursor.fetchone()[0]
        print(f"  - {table[0]}: {count} строк")
    
    conn.close()