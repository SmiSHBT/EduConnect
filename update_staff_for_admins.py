import sqlite3

# Connect to the SQLite database
conn = sqlite3.connect('db.sqlite3')
cursor = conn.cursor()

# Set is_staff=1 for users who have role='admin'
cursor.execute("UPDATE users_user SET is_staff=1 WHERE role=?", ('admin',))

# Show affected rows and current admin users
cursor.execute('SELECT id, username, role, is_staff FROM users_user WHERE role=?', ('admin',))
results = cursor.fetchall()

print(f'Updated {cursor.rowcount} user(s) to is_staff=1 where role=admin')
print('\nAdmin users:')
for row in results:
    user_id, username, role, is_staff = row
    print(f'  - ID: {user_id}, Username: {username}, Role: {role}, is_staff: {is_staff}')

conn.commit()
conn.close()
print('\nDatabase updated successfully!')
