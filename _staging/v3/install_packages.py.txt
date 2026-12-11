# install_packages.py  (setup script - run with PyCharm's Run button)
# 1. Installs the packages      (pip install -r requirements.txt)
# 2. Updates + fills the database (migrate_columns, seed_data, add_contacts, add_tables,
#                                  add_venues, upgrade_v2, upgrade_v3)
# 3. Starts the API              (python run_api.py)  -> http://127.0.0.1:8000/docs
# Stop the API with the red square in the Run panel.

import subprocess
import sys

subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
print("All packages installed!\n")

subprocess.check_call([sys.executable, "migrate_columns.py"])
print()

subprocess.check_call([sys.executable, "seed_data.py"])
print()

subprocess.check_call([sys.executable, "add_contacts.py"])
print()

subprocess.check_call([sys.executable, "add_tables.py"])
print()

subprocess.check_call([sys.executable, "add_venues.py"])
print()

subprocess.check_call([sys.executable, "upgrade_v2.py"])
print()

subprocess.check_call([sys.executable, "upgrade_v3.py"])
print()

print("Starting the API... open http://127.0.0.1:8000/docs")
subprocess.call([sys.executable, "run_api.py"])
