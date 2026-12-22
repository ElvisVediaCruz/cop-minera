# Despliegue en la nube

| Parte | Servicio | Qué guarda |
| --- | --- | --- |
| Frontend (React) | **Vercel** | La página compilada (`frontend/`) |
| Backend (Flask) | **Render** | La API, en el entorno de Python de Render (sin Docker) |
| Base de datos | **MongoDB Atlas** | Todos los datos |
| Archivos | **Cloudflare R2** | Documentos de socios y certificados médicos |

```
Navegador ──> Vercel (página) ──> Render (API /api/v1) ──> MongoDB Atlas
                                                      └──> Cloudflare R2 (archivos)
```

Render y Vercel despliegan desde **GitHub**, así que primero el proyecto debe estar en un
repositorio. El `.gitignore` ya excluye `.env`, `node_modules`, `dist` y la carpeta `mongo/`
con el instalador de Compass.

Docker se usa solo para trabajar en su PC; en la nube cada parte corre directo en su servicio.

Siga los pasos en este orden: cada uno da un dato que pide el siguiente.

---

## 1. MongoDB Atlas

1. *Database Access*: cree un usuario solo para la aplicación (rol `readWrite` sobre la base
   `cop_minera`) con una contraseña larga.
2. *Network Access* > *Add IP Address* > **`0.0.0.0/0`** (permitir desde cualquier lugar).
   Render (plan gratuito) no tiene una IP de salida fija, así que es necesario. La protección
   es la contraseña del usuario.
3. *Connect* > *Drivers*: copie la URI `mongodb+srv://...`. Si la contraseña tiene
   caracteres especiales, codifíquelos (vea `.env.example`).

## 2. Cloudflare R2

1. En Cloudflare: *R2 Object Storage* > *Create bucket* > nombre **`cop-minera-archivos`**.
   Déjelo **privado**: no active el acceso público. Los archivos se descargan a través del
   backend, que revisa los permisos.
2. *R2* > *Manage R2 API Tokens* > *Create API token*:
   - Permiso: **Object Read & Write**
   - Alcance: solo el bucket `cop-minera-archivos`
3. Anote tres datos (el secreto se muestra una sola vez):
   - **Account ID** (aparece en la página principal de R2)
   - **Access Key ID**
   - **Secret Access Key**

## 3. Render (backend)

1. *New* > *Blueprint* > elija el repositorio. Render lee `render.yaml` y crea el servicio
   `cop-minera-api`.
2. Complete las variables que pide:

   | Variable | Valor |
   | --- | --- |
   | `MONGO_URI` | La URI de Atlas (paso 1) |
   | `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` | Los datos de R2 (paso 2) |
   | `CORS_ORIGINS` | Por ahora `http://localhost:5173`; se cambia en el paso 5 |

   `JWT_SECRET_KEY` la genera Render sola.
3. Espere a que termine el despliegue y abra
   `https://cop-minera-api.onrender.com/api/v1/salud` (la dirección exacta aparece en el panel).
   Debe responder `{"estado": "ok"}`.
4. En *Logs* del primer despliegue busque **`WeasyPrint OK`**. Si en su lugar aparece
   `AVISO: WeasyPrint no encuentra Pango`, el sistema funciona pero los reportes PDF no
   (vea «Qué tener en cuenta»).

## 4. Vercel (frontend)

1. *Add New* > *Project* > elija el repositorio.
2. **Root Directory: `frontend`**. Vercel detecta Vite y usa `frontend/vercel.json`.
3. *Environment Variables*:

   | Variable | Valor |
   | --- | --- |
   | `VITE_API_URL` | `https://cop-minera-api.onrender.com/api/v1` (la de Render + `/api/v1`) |

4. *Deploy*. Anote la dirección que le da Vercel, por ejemplo `https://cop-minera.vercel.app`.

> `VITE_API_URL` se usa al **compilar**: si la cambia, vuelva a desplegar en Vercel.

## 5. Conectar los dos

En Render > *Environment*, cambie `CORS_ORIGINS` por la dirección de Vercel, **sin barra al
final**: `https://cop-minera.vercel.app`. Render se reinicia solo.

## 6. Crear el presidente

El *Shell* de Render no está disponible en el plan gratuito, así que el backend crea el
presidente al arrancar si encuentra estas variables:

1. En Render > *Environment* agregue:

   | Variable | Valor |
   | --- | --- |
   | `PRESIDENTE_USUARIO` | `presidente` (u otro nombre) |
   | `PRESIDENTE_PASSWORD` | La contraseña, mínimo 8 caracteres |
   | `PRESIDENTE_NOMBRES` | Nombres del presidente |
   | `PRESIDENTE_APELLIDOS` | Apellidos del presidente |
   | `PRESIDENTE_CI` | CI del presidente |

2. *Save Changes*. Render se reinicia; en *Logs* debe aparecer
   `PRESIDENTE: cuenta «presidente» creada`.
3. Ingrese en la dirección del frontend con ese usuario y contraseña.
4. **Borre las cinco variables `PRESIDENTE_*`** de Render. Si ya existe un presidente, el
   backend no cambia nada aunque las variables sigan puestas, pero la contraseña no debe
   quedar guardada en el panel.

---

## Qué tener en cuenta

- **Render gratuito se duerme** tras 15 minutos sin visitas. La primera visita después
  tarda alrededor de un minuto en responder. Mientras duerme, las tareas automáticas
  (cerrar listas vencidas, alertas de inventario) no corren: se ejecutan al despertar. Con
  el plan *Starter* (de pago) no se duerme.
- **Reportes PDF (WeasyPrint).** Necesitan la librería del sistema Pango. Sin Docker no se
  puede instalar a mano: depende de que el entorno de Python de Render ya la traiga. Si el
  aviso del paso 3 aparece, al pedir un PDF el sistema muestra «El servidor no puede generar
  PDF» y el resto sigue funcionando. Las salidas serían cambiar a una librería de PDF hecha
  solo en Python o usar Docker únicamente para el backend.
- **Una sola instancia.** Las tareas automáticas viven dentro del proceso del backend
  (`gunicorn.conf.py`, `workers = 1`). Si en Render sube a varias instancias, ponga
  `INICIAR_TAREAS=0` en todas menos una, o las tareas se repetirán.
- **Respaldos.** El plan gratuito de Atlas (M0) no hace copias automáticas. Haga una
  copia periódica con `mongodump --uri "<MONGO_URI>"` o pase a un plan con respaldos.
- **Archivos en desarrollo.** En su PC sigue `ALMACENAMIENTO=local` (volumen de Docker).
  Si pone `r2` en su `.env`, los archivos subidos en local también irán al bucket.
- **Despliegues automáticos.** Cada `git push` a la rama principal vuelve a desplegar:
  Vercel siempre y Render solo si cambió algo en `backend/`.
