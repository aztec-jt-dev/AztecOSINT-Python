import json

VIS_JS_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Nexus Graph</title>
    <script type="text/javascript" src="https://unpkg.com/vis-network/standalone/umd/vis-network.min.js"></script>
    <style type="text/css">
        body, html {
            height: 100%;
            margin: 0;
            background-color: #1e1e1e;
            color: #d3d3d3;
            font-family: sans-serif;
        }
        #mynetwork {
            width: 100%;
            height: 100%;
            border: 1px solid #444;
        }
    </style>
</head>
<body>
<div id="mynetwork"></div>
<script type="text/javascript">
    // Data injected by Python
    var nodes = new vis.DataSet(__NODES__);
    var edges = new vis.DataSet(__EDGES__);

    var container = document.getElementById('mynetwork');
    var data = {
        nodes: nodes,
        edges: edges
    };
    var options = {
        nodes: {
            shape: 'dot',
            size: 16,
            font: { color: '#ffffff' },
            borderWidth: 2
        },
        edges: {
            width: 2,
            color: { color: '#888' },
            smooth: { type: 'continuous' }
        },
        physics: {
            stabilization: false,
            barnesHut: {
                gravitationalConstant: -8000,
                springConstant: 0.04,
                springLength: 95
            }
        }
    };
    var network = new vis.Network(container, data, options);
</script>
</body>
</html>
"""

def generate_graph_html(nodes_list, edges_list):
    """
    Injects Python list data into the HTML template.
    """
    html = VIS_JS_TEMPLATE.replace("__NODES__", json.dumps(nodes_list))
    html = VIS_JS_TEMPLATE.replace("__NODES__", json.dumps(nodes_list)).replace("__EDGES__", json.dumps(edges_list))
    return html
