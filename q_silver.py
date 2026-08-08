import sqlite3
c = sqlite3.connect('db.sqlite3')
c.row_factory = sqlite3.Row
print('--- Upgrades (options est_upgrade=1) ---')
for r in c.execute(\"\"\"SELECT o.id, o.nom, o.package_id, o.package_reference_id, p.nom AS pkg, pr.nom AS ref
                      FROM packages_option pkg_opt o
                      LEFT JOIN packages_package p ON p.id = o.package_id
                      LEFT JOIN packages_package pr ON pr.id = o.package_reference_id
                      WHERE o.est_upgrade = 1\"\"\"):
    print(dict(r))
print()
print('--- Options normales actives par package ---')
for r in c.execute(\"\"\"SELECT p.id, p.nom, o.id AS opt_id, o.nom AS opt_nom, o.active
                      FROM packages_package p
                      JOIN packages_option o ON o.package_id = p.id
                      WHERE o.est_upgrade = 0 AND o.active = 1
                      ORDER BY p.id\"\"\"):
    print(dict(r))
