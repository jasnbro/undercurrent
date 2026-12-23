# ATLAS

*one home server, three different jobs*

---

This page and my workout log run on the same machine. If I take the database offline to restore a backup, you can still read this page. I designed the portfolio to have fewer moving parts than the apps it describes.

## From your browser to my house

ATLAS is my home server. Undercurrent is the collection of tools I run on it. A Cloudflare Tunnel connects the server to the web without opening inbound ports on my router. The hostname determines which container handles a request.

| Destination | What answers | Where the data lives |
| --- | --- | --- |
| jasnbro.com and undercurrentlabs.dev | Nginx serves the same Astro build | Markdown and YAML in Git |
| [Mindless Meals](/work/mindless-meals) | Flask handles recipes and meal plans | A dedicated PostgreSQL database |
| [Gym Log](/work/gym-log) | Flask serves the training plan and records sets | YAML in Git for plans, PostgreSQL for workouts |

## What I share and what I separate

I run one PostgreSQL server. Each app has its own database, so I can change a recipe table without coordinating a workout migration. I have one database server to maintain, and both apps depend on it. A server outage affects both.

The same trade-off applies to the hardware. Running everything at home keeps costs low. A power or internet outage can take every site offline. For personal projects, I accept that downtime.

## How a change reaches this page

I edit the content in Git. GitHub Actions checks the build, then a runner on ATLAS builds a versioned Docker image after the change lands on main. The deployment switches the site to that image and checks its health. If the check fails, the script switches back.

That rollback covers the site. Recovering a lost workout takes a different tool, so I keep database backups and restore scripts alongside the deployment tooling.

[Explore the source on GitHub](https://github.com/jasnbro/undercurrent)
