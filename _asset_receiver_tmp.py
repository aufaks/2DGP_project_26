import sys, base64
with open(sys.argv[1], 'wb') as f:
    for line in sys.stdin:
        if line.strip() == 'END':
            break
        f.write(base64.b64decode(line))
