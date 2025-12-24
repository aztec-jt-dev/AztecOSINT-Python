import json

D3_CANVAS_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <script src="https://d3js.org/d3.v7.min.js"></script>
    <!-- Qt WebChannel for JS-to-Python communication -->
    <script src="qrc:///qtwebchannel/qwebchannel.js"></script>
    <style>
        body { margin: 0; background-color: #0f172a; overflow: hidden; font-family: sans-serif; }
        .node { stroke: #1e293b; stroke-width: 2px; cursor: pointer; }
        .link { stroke: #334155; stroke-opacity: 0.6; stroke-width: 1.5px; }
        .label { fill: #94a3b8; font-size: 10px; pointer-events: none; }
        #canvas { width: 100vw; height: 100vh; }
        .tooltip {
            position: absolute; background: rgba(15, 23, 42, 0.9);
            color: #f1f5f9; padding: 8px; border-radius: 4px;
            border: 1px solid #38bdf8; pointer-events: none; font-size: 12px; visibility: hidden;
        }
    </style>
</head>
<body>
    <div id="tooltip" class="tooltip"></div>
    <svg id="canvas"></svg>
    <script>
        var backend;
        new QWebChannel(qt.webChannelTransport, function (channel) {
            backend = channel.objects.backend;
        });

        const data = { nodes: __NODES__, links: __LINKS__ };
        const svg = d3.select("#canvas");
        const width = window.innerWidth;
        const height = window.innerHeight;
        const tooltip = d3.select("#tooltip");

        const simulation = d3.forceSimulation(data.nodes)
            .force("link", d3.forceLink(data.links).id(d => d.id).distance(100))
            .force("charge", d3.forceManyBody().strength(-300))
            .force("center", d3.forceCenter(width / 2, height / 2));

        const g = svg.append("g");

        svg.call(d3.zoom().on("zoom", (event) => {
            g.attr("transform", event.transform);
        }));

        const link = g.append("g")
            .selectAll("line")
            .data(data.links)
            .join("line")
            .attr("class", "link");

        const node = g.append("g")
            .selectAll("circle")
            .data(data.nodes)
            .join("circle")
            .attr("class", "node")
            .attr("r", 10)
            .attr("fill", d => d.color || "#38bdf8")
            .on("mouseover", (event, d) => {
                tooltip.style("visibility", "visible").html(`<b>${d.label}</b><br>${d.group}`);
            })
            .on("mousemove", (event) => {
                tooltip.style("top", (event.pageY - 10) + "px").style("left", (event.pageX + 10) + "px");
            })
            .on("mouseout", () => tooltip.style("visibility", "hidden"))
            .on("contextmenu", (event, d) => {
                event.preventDefault();
                if (backend) {
                    // Send node data to Python to show QMenu
                    backend.on_node_right_click(d.id, d.label, d.group);
                }
            })
            .call(d3.drag()
                .on("start", dragstarted)
                .on("drag", dragged)
                .on("end", dragended));

        const labels = g.append("g")
            .selectAll("text")
            .data(data.nodes)
            .join("text")
            .attr("class", "label")
            .attr("dy", -12)
            .attr("text-anchor", "middle")
            .text(d => d.label);

        simulation.on("tick", () => {
            link.attr("x1", d => d.source.x)
                .attr("y1", d => d.source.y)
                .attr("x2", d => d.target.x)
                .attr("y2", d => d.target.y);

            node.attr("cx", d => d.x)
                .attr("cy", d => d.y);
            
            labels.attr("x", d => d.x)
                  .attr("y", d => d.y);
        });

        function dragstarted(event) {
            if (!event.active) simulation.alphaTarget(0.3).restart();
            event.subject.fx = event.subject.x;
            event.subject.fy = event.subject.y;
        }
        function dragged(event) {
            event.subject.fx = event.x;
            event.subject.fy = event.y;
        }
        function dragended(event) {
            if (!event.active) simulation.alphaTarget(0);
            event.subject.fx = null;
            event.subject.fy = null;
        }
    </script>
</body>
</html>
"""

def generate_canvas_html(nodes, links):
    return D3_CANVAS_TEMPLATE.replace("__NODES__", json.dumps(nodes)).replace("__LINKS__", json.dumps(links))