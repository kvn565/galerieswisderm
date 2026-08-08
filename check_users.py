import sqlite3
for path in ['db.sqlite3', 'dist/db.sqlite3']:
    print('====', path, '====')
    c = sqlite3.connect(path)
    try:
        rows = c.execute("select id, username, is_superuser, is_staff, is_active, actif, societe_id from superadmin_utilisateur").fetchall()
        for r in rows:
            print(r)
    except Exception as e:
        print('ERREUR:', e)
    c.close()
