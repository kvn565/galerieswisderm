import sqlite3
for p in ['dist/db.sqlite3', 'dist/Facturation/db.sqlite3']:
    try:
        c = sqlite3.connect(p)
        rows = c.execute("select id, package_id, package_reference_id, libelle, est_upgrade from packages_packageoption where est_upgrade=1").fetchall()
        print(p, '->', rows)
        c.close()
    except Exception as e:
        print(p, 'ERREUR', e)
