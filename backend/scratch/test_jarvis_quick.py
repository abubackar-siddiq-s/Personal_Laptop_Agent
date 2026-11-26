import httpx

client = httpx.Client(headers={'X-Requested-With': 'LAPTOP_AI'}, timeout=10.0)
client.post('http://127.0.0.1:8000/api/auth/setup', json={'setup_ticket': 'local'})
r = client.post('http://127.0.0.1:8000/api/jarvis/codeact', json={'code': 'total = sum([1, 2, 3, 4, 5])\nprint("Sum is:", total)'})
print('CodeAct status:', r.status_code, r.json())

m = client.get('http://127.0.0.1:8000/api/jarvis/metrics')
print('Metrics:', m.status_code, m.json())
