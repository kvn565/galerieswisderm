import sqlite3
c = sqlite3.connect('dist/db.sqlite3')
rows = c.execute("select id, package_id, package_reference_id, libelle, est_upgrade from packages_packageoption where est_upgrade=1").fetchall()
print(rows)
c.close()
