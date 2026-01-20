#!/bin/bash
echo "=== Batfish Diagnosis ==="
echo ""
echo "1. Docker Container Status:"
docker ps -a | grep batfish
echo ""

echo "2. Port Mapping:"
docker port batfish
echo ""

echo "3. Listening Logs:"
docker logs batfish | grep -i "listening"
echo ""

echo "4. Coordinator Logs:"
docker logs batfish | grep -i "coordinator" | tail -10
echo ""

echo "5. Error Logs:"
docker logs batfish | grep -i "error" | tail -10
echo ""

echo "6. Process List:"
docker exec batfish ps aux | grep -E "(java|python)" | head -10
echo ""

echo "7. Port 9996 Connection Test:"
timeout 5 curl -v http://localhost:9996 2>&1 || echo "Connection failed or timeout"
echo ""

echo "8. First 100 lines of logs:"
docker logs batfish | head -100