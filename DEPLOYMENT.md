# Deployment

| | |
|---|---|
| URL | https://bazar.remesh.cz (covered by the `*.remesh.cz` wildcard DNS record) |
| Server | Bombur (SSH access: see the private bombur-infra notes) |
| Deploy dir | `/home/deploy/DOCKER/bazar` (`compose.yaml` + `.env`, from `bombur-onboard`) |
| Container | `bazar-web`, Caddy static server on port 8080, on the `proxy` network |
| Image | `ghcr.io/ciakval/bazar:<git sha>` |
| `.env` | only the CI-managed keys from `.env.example`; there are no secrets |

Content is baked into the image, so nothing persists on the server. Rolling back the image also rolls back the content.

## How a deploy happens

Pushing to `main` runs GitHub Actions: the tests (including a build of the real items), then the Docker build, a push to GHCR, and `bombur-deploy bazar <sha>` over the restricted SSH key.

## One-time setup

1. Create the **public** GitHub repo and push: `gh repo create ciakval/bazar --public --source=. --remote=origin --push`. Run `make setup` first, so the photo check is active.
2. Protect `main` (Settings → Branches: block force pushes and deletion).
3. From the repo root: `~/GIT/bombur-deploy/bin/bombur-onboard bazar 8080`
4. Re-run the workflow, or push, and check: `curl -I https://bazar.remesh.cz`

## Operations

```sh
ssh <admin>@bombur   # port and user: see the private bombur-infra notes
sudo -u deploy sh -c 'cd /home/deploy/DOCKER/bazar && docker compose ps'      # or: logs -f / restart
sudo journalctl -t bombur-deploy                                              # deploy history
# Rollback: re-run an older successful Actions run, or
sudo -u deploy sh -c 'cd /home/deploy/DOCKER/bazar && sed -i "s/^IMAGE_TAG=.*/IMAGE_TAG=<older sha>/" .env && docker compose up -d'
```

Changing `compose.yaml` means re-running `bombur-onboard bazar 8080`.
