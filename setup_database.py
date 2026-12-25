"""Run once, while the local MySQL server is running."""
import MySQLdb
from config.database import connection_options
c = connection_options()
db = MySQLdb.connect(host=c["host"], port=int(c["port"]), user=c["user"], passwd=c["password"], charset="utf8mb4")
try:
    with db.cursor() as cursor:
        cursor.execute("CREATE DATABASE IF NOT EXISTS `" + c["name"] + "` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    print("MySQL database ready:", c["name"])
finally:
    db.close()
