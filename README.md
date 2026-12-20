# Sistema de gestión — Cooperativa minera El Azulejo R.L.

Aplicación web con **Flask + MongoDB** (backend) y **React + Ant Design** (frontend). Todo corre en Docker, así que no hace falta instalar Python, Node ni MongoDB. La base de datos está en **MongoDB Atlas** (en la nube).

## Requisitos

- [Docker Desktop](https://www.docker.com/products/docker-desktop/)

## Primera vez

1. Copie el archivo de configuración y complete `MONGO_URI` (la URI de Atlas, con usuario y
   contraseña) y `JWT_SECRET_KEY` (texto largo y aleatorio). En Atlas, en *Network Access*,
   agregue la IP pública de este equipo (y después la del servidor), o no podrá conectarse.

   ```bash
   cp .env.example .env        # en Windows (PowerShell): Copy-Item .env.example .env
   ```

2. Levante los servicios (la primera vez descarga e instala todo, tarda unos minutos):

   ```bash
   docker compose up --build
   ```

3. En otra terminal, cree la cuenta inicial del presidente (pide nombres, CI y contraseña):

   ```bash
   docker compose exec backend flask --app run crear-presidente
   ```

4. Abra <http://localhost:5173> e ingrese con el usuario `presidente`.

## Uso diario

| Acción | Comando |
| --- | --- |
| Levantar el sistema | `docker compose up` |
| Detenerlo | `docker compose down` |
| Ejecutar las pruebas del backend | `docker compose exec backend pytest` |
| Ver los registros del backend | `docker compose logs -f backend` |

Los datos están en MongoDB Atlas. Para verlos con MongoDB Compass use la misma URI del `.env`.

## Estructura

```
backend/    API Flask (app/, tests/)
frontend/   Aplicación React (src/)
```

## Despliegue en la nube

Vercel (frontend), Render (backend), MongoDB Atlas (datos) y Cloudflare R2 (archivos):
vea [DESPLIEGUE.md](DESPLIEGUE.md).
