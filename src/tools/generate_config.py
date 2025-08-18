import pandas as pd
import os, sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import sync_engine


def generate_config():
    table1 = pd.DataFrame({
        'id': [1, 2, 3],
        'name': ['a', 'b', 'c']
    })
    table2 = pd.DataFrame({
        'id': [1, 2, 3],
        'name': ['a', 'b', 'c']
    })
    table1.to_sql('config1', sync_engine, if_exists='replace', index=False)
    table2.to_sql('config2', sync_engine, if_exists='replace', index=False)


if __name__ == '__main__':
    generate_config()