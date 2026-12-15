# Mesh Failover Lab

Open **Mesh_Failover_Lab.html** in a browser. The entire simulator runs in that file and works offline. Click **Present** to enlarge the topology, route, and metrics for a projector.

## A 90-second demo

1. Click **Start traffic** and trace a packet from S through A and B to T. Point out the dotted links that provide backup paths.
2. Choose **Relay failure**. B goes offline immediately. Its neighbors time it out, routing updates spread, and the path switches to S → C → D → E → T. Point to the convergence timer and the dropped packets.
3. Choose **Weak link** and click **Compare routes**. The lab sends 200 simulated packets per routing metric after convergence. With a 38% per-attempt success rate on B–T, hop count delivers 79 packets and link cost (ETX) delivers 197 in the seeded comparison.
4. Choose **Partition**. Both links out of S go down, so S has no route to T even though the other nodes remain connected. Select **Healthy mesh** to restore the path.

Click a node to see its next hop and known neighbors. Toggle **Control traffic** to see neighbor messages and route advertisements. Hover over or select a packet in the trace to see its path and delivery outcome.

| Shortcut | Action |
| --- | --- |
| Space | Start or pause |
| . | Advance one 100 ms simulation tick |
| 1–4 | Select a scenario |
| F | Toggle presentation mode |
| R | Reset the simulation |

## Networking model

The simulation starts with a discovered partial mesh. Each router sends a HELLO every 200 ms and expires a neighbor after 600 ms without hearing from it. Each router floods numbered advertisements and runs Dijkstra on its own link-state database. Every forwarding decision uses the current router’s next hop.

The link-cost setting uses the symmetric approximation 1/p for a link whose per-hop success probability is p. The model makes a single data delivery attempt per hop. Data links may lose packets, while connected links carry control messages reliably. The timer reports simulated time. Convergence is measured from the selected fault until all online nodes compute routes to T that agree with the updated topology. Delivery shows completed packets since reset.

[Link-state routing reference](https://www.rfc-editor.org/rfc/rfc7181) · [ETX reference](https://www.rfc-editor.org/rfc/rfc8966.html#appendix-A.2.2)

## Source files

- src/index.html and src/styles.css contain the page and presentation layout.
- src/simulator.js contains the topology, routing, and packet model.
- src/app.js connects the controls and visualization to the simulator.
- tests/simulator.test.cjs checks routing, failure recovery, and the comparison.

If you edit the source, run these commands from the project folder with Node.js 20 or newer.

    node --test tests/simulator.test.cjs
    node scripts/build.mjs

The build refreshes Mesh_Failover_Lab.html and dist/index.html. The runnable HTML is already included.

The visual design review followed [Unslop by Damir Sokolovsky](https://github.com/heydamir/unslop).
