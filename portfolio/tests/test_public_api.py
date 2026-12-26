"""Exercise the deployed FastAPI entrypoint with real, bundled model inference."""
import unittest
from fastapi.testclient import TestClient
from api.analyst import app

class PublishedApi(unittest.TestCase):
    def test_readonly_questions(self):
        with TestClient(app) as client:
            for key, question, expected in [
                ('retail','What share of revenue came from the top 75 products?','26.43%'),
                ('pharma','Compare 5 vs 10 vs 20 reviews','39.71%'),
                ('delivery','Compare RJ and SP','4.49%'),
                ('hospital','What percent of patients aged 50-59 came back?','7.12%'),
            ]:
                path='/api/analyst?project='+key
                self.assertEqual(client.get(path).json()['engine'],'MiniLM')
                report=client.post(path,json={'question':question}).json()
                self.assertIn(expected,report['summary'])
                self.assertTrue(report['findings'][0]['rows'])
                self.assertEqual(client.post(path,json={'sql':'SELECT 1'}).status_code,422)
                self.assertEqual(client.post(path,json={'question':'What is the weather?'}).status_code,422)
            self.assertIn('45.05%',client.get('/api/analyst?report=1').text)
            self.assertEqual(client.get('/api/analyst?project=unknown').status_code,404)
            self.assertEqual(client.post('/api/analyst',json={'question':'x'*5000}).status_code,413)
