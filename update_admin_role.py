import sqlite3

# Connect to the SQLite database
conn = sqlite3.connect('db.sqlite3')
cursor = conn.cursor()

# Update all staff users to have admin role
cursor.execute('UPDATE users_user SET role=? WHERE is_staff=1', ('admin',))

# Show all staff users
cursor.execute('SELECT id, username, role, is_staff FROM users_user WHERE is_staff=1')
results = cursor.fetchall()

print(f'Updated {cursor.rowcount} staff user(s) with admin role')
print('\nStaff users:')
for row in results:
    user_id, username, role, is_staff = row
    print(f'  - ID: {user_id}, Username: {username}, Role: {role}, is_staff: {is_staff}')

conn.commit()
conn.close()
print('\nDatabase updated successfully!')
