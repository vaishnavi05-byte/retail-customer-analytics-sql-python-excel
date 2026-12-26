"""Exercise the deployed FastAPI entrypoint with real, bundled model inference."""
import unittest
from fastapi.testclient import TestClient
from api.analyst import app

class PublishedApi(unittest.TestCase):
    def test_delivery_rates_and_volume_have_distinct_scopes(self):
        path = '/api/analyst?project=delivery'
        cases = [
            ('What was the overall late delivery rate?', ['6,534', '96,470', '6.77%']),
            ("What's our overall late delivery rate?", ['6.77%']),
            ('Which month had the highest late delivery rate?', ['2018-03', '18.96%']),
            ('Which state had the highest late delivery rate?', ['Alagoas', '21.41%']),
            ('Which state has the most late deliveries?', ['Paulo', '1,820']),
            ('Which states should we investigate first?', ['Rio de Janeiro', '658.5']),
            ('How did deliveries in Rio de Janeiro compare to the national average?', ['12.11%', '6.77%']),
            ('Why did late orders rise from February to March 2018?', ['+402', '+63.3', '+338.7']),
        ]
        with TestClient(app) as client:
            for question, expected in cases:
                with self.subTest(question=question):
                    response = client.post(path, json={'question':question})
                    self.assertEqual(response.status_code, 200)
                    answer = response.json()
                    for value in expected:
                        self.assertIn(value, answer['summary'])
                    self.assertTrue(answer['findings'][0]['rows'])
            cause = client.post(path, json={'question':'What were the main causes of late delivery?'})
            self.assertEqual(cause.status_code, 422)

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
