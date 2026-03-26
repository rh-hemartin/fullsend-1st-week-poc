# Fullsend PoC 1st week

It uses SMEE to forward webhooks from GitHb:

```bash
npx smee-client --url <your-smee-url> --path /webhook --port 5000
```

```bash
python main.py
```

It assumes a lot of things about your environment
