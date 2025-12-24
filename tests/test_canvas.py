import unittest
from nexus_osint.views.canvas_renderer import generate_canvas_html

class TestCanvasRenderer(unittest.TestCase):
    def test_generate_canvas_html(self):
        nodes = [{"id": "1", "label": "Node 1"}]
        links = [{"source": "1", "target": "2"}]
        
        html = generate_canvas_html(nodes, links)
        
        self.assertIn("Node 1", html)
        self.assertIn("\"source\": \"1\"", html)
        self.assertIn("d3.v7.min.js", html)
        self.assertIn("<svg id=\"canvas\">", html)
