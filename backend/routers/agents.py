from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from agents.orchestrator import route_message

router = APIRouter()


class RouteRequest(BaseModel):
    message: str
    channel_hint: str | None = None
    discord_user: str | None = None
    session_id: str | None = None


class DevisRequest(BaseModel):
    description: str


@router.post("/route")
async def route_agent(req: RouteRequest):
    result = await route_message(
        message=req.message,
        channel_hint=req.channel_hint,
        discord_user=req.discord_user,
    )
    return result


@router.get("/status")
async def agents_status():
    return {
        "orchestrator": "operational",
        "commercial": "operational",
        "drive": "operational",
        "social": "operational",
    }


@router.get("/logs")
async def get_logs(limit: int = 20, agent: str | None = None):
    try:
        from database import AsyncSessionLocal
        from models.task_log import TaskLog
        from sqlalchemy import select

        async with AsyncSessionLocal() as db:
            q = select(TaskLog).order_by(TaskLog.created_at.desc()).limit(limit)
            if agent:
                q = q.where(TaskLog.agent == agent)
            result = await db.execute(q)
            logs = result.scalars().all()
            return [
                {
                    "id": str(l.id),
                    "agent": l.agent,
                    "action": l.action,
                    "status": l.status,
                    "discord_user": l.discord_user,
                    "duration_ms": l.duration_ms,
                    "error_message": l.error_message,
                    "created_at": l.created_at.isoformat() if l.created_at else None,
                }
                for l in logs
            ]
    except Exception:
        return []


@router.get("/stats")
async def agents_stats():
    """Statistiques par agent : total actions, succès, erreurs, dernière activité."""
    agent_keys = ["commercial", "drive", "social"]
    empty = {"total": 0, "success": 0, "errors": 0, "last_activity": None, "avg_duration_ms": 0}

    try:
        from database import AsyncSessionLocal
        from models.task_log import TaskLog
        from sqlalchemy import select, func, case

        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(
                    TaskLog.agent,
                    func.count(TaskLog.id).label("total"),
                    func.count(case((TaskLog.status == "success", 1))).label("success_count"),
                    func.count(case((TaskLog.status == "error", 1))).label("error_count"),
                    func.max(TaskLog.created_at).label("last_activity"),
                    func.avg(TaskLog.duration_ms).label("avg_duration_ms"),
                ).group_by(TaskLog.agent)
            )
            rows = result.all()

        stats: dict = {}
        for row in rows:
            stats[row.agent] = {
                "total": row.total or 0,
                "success": int(row.success_count or 0),
                "errors": int(row.error_count or 0),
                "last_activity": row.last_activity.isoformat() if row.last_activity else None,
                "avg_duration_ms": int(row.avg_duration_ms or 0),
            }
        for a in agent_keys:
            if a not in stats:
                stats[a] = dict(empty)
        return stats

    except Exception:
        return {a: dict(empty) for a in agent_keys}


@router.post("/commercial/devis")
async def trigger_devis(req: DevisRequest):
    """Déclenche la génération d'un devis depuis le dashboard."""
    from agents.commercial_agent import handle_devis
    result = await handle_devis(
        message=req.description,
        extracted_data={},
        discord_user="dashboard",
    )
    if result["status"] == "error":
        raise HTTPException(status_code=500, detail=result["message"])
    # Ne pas retourner les bytes PDF dans la réponse JSON
    result.pop("pdf_bytes", None)
    return result


async def _save_messages(session_id: str, user_id: str, user_msg: str, reply: str, agent: str, intent: str, data: dict | None):
    """Persiste le message utilisateur et la réponse en base."""
    import uuid
    from database import AsyncSessionLocal
    from models.chat_message import ChatMessage

    sid = session_id or str(uuid.uuid4())
    async with AsyncSessionLocal() as db:
        db.add(ChatMessage(session_id=sid, role="user", content=user_msg, agent=agent, intent=intent, user_id=user_id))
        db.add(ChatMessage(session_id=sid, role="assistant", content=reply, agent=agent, intent=intent, data=data, user_id=user_id))
        await db.commit()
    return sid


@router.get("/chat/history")
async def chat_history(session_id: str = Query(...), limit: int = 50):
    """Retourne l'historique d'une session de chat."""
    from database import AsyncSessionLocal
    from models.chat_message import ChatMessage
    from sqlalchemy import select

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(ChatMessage)
            .where(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.created_at.asc())
            .limit(limit)
        )
        msgs = result.scalars().all()
    return [
        {
            "id": str(m.id),
            "role": m.role,
            "content": m.content,
            "agent": m.agent,
            "intent": m.intent,
            "data": m.data,
            "created_at": m.created_at.isoformat() if m.created_at else None,
        }
        for m in msgs
    ]


@router.get("/chat/sessions")
async def chat_sessions(limit: int = 20):
    """Retourne les sessions récentes avec le premier message."""
    from database import AsyncSessionLocal
    from models.chat_message import ChatMessage
    from sqlalchemy import select, func

    async with AsyncSessionLocal() as db:
        # Dernier message par session
        subq = (
            select(ChatMessage.session_id, func.max(ChatMessage.created_at).label("last_at"))
            .group_by(ChatMessage.session_id)
            .order_by(func.max(ChatMessage.created_at).desc())
            .limit(limit)
            .subquery()
        )
        result = await db.execute(
            select(ChatMessage)
            .join(subq, (ChatMessage.session_id == subq.c.session_id) & (ChatMessage.created_at == subq.c.last_at))
            .order_by(ChatMessage.created_at.desc())
        )
        msgs = result.scalars().all()
    return [
        {
            "session_id": m.session_id,
            "last_message": m.content[:80],
            "agent": m.agent,
            "user_id": m.user_id,
            "last_at": m.created_at.isoformat() if m.created_at else None,
        }
        for m in msgs
    ]


@router.post("/chat")
async def chat_with_agents(req: RouteRequest):
    """Interface de chat : route + exécute + retourne une réponse conversationnelle."""
    import uuid
    route = await route_message(
        message=req.message,
        channel_hint=req.channel_hint,
        discord_user=req.discord_user,
    )
    agent = route.get("agent", "orchestrator")
    intent = route.get("intent", "")
    user = req.discord_user or "chat"
    session_id = req.session_id or str(uuid.uuid4())

    reply = ""
    data = None

    if agent == "commercial":
        if intent in ("devis", "quote", "proposal"):
            from agents.commercial_agent import handle_devis
            from database import AsyncSessionLocal
            from models.client import Client
            from sqlalchemy import select as sa_select

            extracted = route.get("extracted_data", {})
            has_client = bool(
                extracted.get("client") or
                extracted.get("client_name") or
                # Claude a peut-être extrait le nom dans le message
                any(k in req.message.lower() for k in ["pour ", "client ", "société "])
            )

            # Si pas de client précisé ET des clients existent → proposer la sélection
            async with AsyncSessionLocal() as db:
                clients_res = await db.execute(sa_select(Client).order_by(Client.created_at.desc()).limit(10))
                existing_clients = clients_res.scalars().all()

            if not has_client and existing_clients:
                client_buttons = [{"id": str(c.id), "label": c.name, "sub": c.company or c.type or ""} for c in existing_clients]
                reply = "Pour quel client je génère ce devis ?"
                data = {
                    "action_required": "client_select",
                    "pending_message": req.message,
                    "clients": client_buttons,
                }
            else:
                result = await handle_devis(req.message, extracted, user)
                if result["status"] == "error":
                    reply = f"Je n'ai pas pu générer le devis : {result['message']}"
                else:
                    d = result["devis_data"]
                    items = d.get("items", [])
                    lines = "\n".join(f"• {i['service']} × {i['quantity']} {i['unit']} → {i['total']:.0f}€" for i in items)
                    reply = f"Devis **{result['quote_number']}** créé ✓\n\n{lines}\n\n**Total TTC : {d.get('total_ttc', 0):.0f}€**"
                    if result.get("drive_url"):
                        reply += f"\n\n[Voir le PDF sur Drive]({result['drive_url']})"
                    data = {
                        "quote_number": result["quote_number"],
                        "total_ttc": d.get("total_ttc"),
                        "items": items,
                        "drive_url": result.get("drive_url"),
                    }

        elif intent in ("facture", "invoice"):
            from agents.commercial_agent import handle_facture
            from database import AsyncSessionLocal
            from models.quote import Quote
            from sqlalchemy import select
            import re
            match = re.search(r"KBH-\d{4}-\d{3}", req.message, re.IGNORECASE)
            quote_number = match.group(0).upper() if match else None
            if not quote_number:
                async with AsyncSessionLocal() as db:
                    res = await db.execute(
                        select(Quote).where(Quote.status == "draft").order_by(Quote.created_at.desc()).limit(1)
                    )
                    q = res.scalar_one_or_none()
                    quote_number = q.quote_number if q else None
            if not quote_number:
                reply = "Aucun devis trouvé. Précise le numéro (ex: KBH-2026-001) ou génère d'abord un devis."
            else:
                result = await handle_facture(quote_number, user)
                if result["status"] == "error":
                    reply = f"Erreur : {result['message']}"
                else:
                    inv = result["invoice_data"]
                    reply = f"Facture **{result['invoice_number']}** créée ✓\n\nIssue du devis {inv.get('quote_number')} · Échéance {inv.get('due_date')}\n\n**Total TTC : {inv.get('total_ttc', 0):.0f}€**"
                    data = {
                        "invoice_number": result["invoice_number"],
                        "total_ttc": inv.get("total_ttc"),
                        "due_date": inv.get("due_date"),
                        "drive_url": result.get("drive_url"),
                    }

        elif intent == "liste":
            from database import AsyncSessionLocal
            from models.quote import Quote
            from models.invoice import Invoice
            from sqlalchemy import select
            async with AsyncSessionLocal() as db:
                q_res = await db.execute(select(Quote).where(Quote.status == "draft").order_by(Quote.created_at.desc()).limit(10))
                pending_quotes = q_res.scalars().all()
                i_res = await db.execute(select(Invoice).where(Invoice.status == "pending").order_by(Invoice.created_at.desc()).limit(10))
                pending_invoices = i_res.scalars().all()
            lines = []
            if pending_quotes:
                lines.append(f"**Devis en attente ({len(pending_quotes)}) :**")
                for q in pending_quotes:
                    lines.append(f"• {q.quote_number} — {float(q.total_ttc or 0):.0f}€ TTC")
            else:
                lines.append("Aucun devis en attente.")
            if pending_invoices:
                lines.append(f"\n**Factures non payées ({len(pending_invoices)}) :**")
                for i in pending_invoices:
                    due = i.due_date.strftime("%d/%m/%Y") if i.due_date else "—"
                    lines.append(f"• {i.invoice_number} — {float(i.total_ttc or 0):.0f}€ TTC — échéance {due}")
            else:
                lines.append("\nAucune facture en attente.")
            reply = "\n".join(lines)
            data = {
                "pending_quotes": len(pending_quotes),
                "pending_invoices": len(pending_invoices),
            }

        elif intent == "sync_drive":
            from agents.commercial_agent import sync_documents_to_drive
            result = await sync_documents_to_drive(discord_user=user)
            if result["status"] == "error":
                reply = f"Erreur lors de la synchronisation : {result['message']}"
            else:
                nq = len(result.get("uploaded_quotes", []))
                ni = len(result.get("uploaded_invoices", []))
                reply = f"Synchronisation Drive terminée ✓\n\n{nq} devis et {ni} facture(s) uploadé(s)."
                if result.get("errors"):
                    reply += f"\n{len(result['errors'])} erreur(s)."
                data = result

        else:
            reply = "Agent commercial disponible. Dis-moi ce que tu veux : un devis, une facture ?"

    elif agent == "drive":
        from agents.drive_agent import handle_classement
        result = await handle_classement(discord_user=user, triggered_by="chat")
        if result["status"] == "error":
            reply = f"Erreur Drive : {result.get('message', 'Inconnue')}"
        else:
            n = result.get("classified", 0)
            reply = f"Classement Drive terminé ✓\n\n{n} fichier(s) traité(s)."
            if result.get("errors", 0):
                reply += f"\n{result['errors']} erreur(s)."
            data = result

    elif agent == "social":
        reply = "L'agent Social peut programmer des posts sur vos réseaux. Dis-moi le contenu, la plateforme (Instagram, LinkedIn…) et la date souhaitée."

    elif agent == "orchestrator":
        extracted = route.get("extracted_data", {})

        if intent == "add_client":
            name = extracted.get("name") or extracted.get("client_name") or extracted.get("nom")
            if not name:
                # Demander le nom si absent
                reply = "Quel est le **nom** du client ? (tu peux aussi préciser email, téléphone, entreprise)"
                data = {"action_required": "need_client_name"}
            else:
                from database import AsyncSessionLocal
                from models.client import Client
                from sqlalchemy import select as sa_sel
                async with AsyncSessionLocal() as db:
                    existing = (await db.execute(sa_sel(Client).where(Client.name.ilike(name)))).scalar_one_or_none()
                    if existing:
                        reply = f"Le client **{existing.name}** existe déjà."
                        data = {"client_id": str(existing.id), "client_name": existing.name}
                    else:
                        c = Client(
                            name=name,
                            email=extracted.get("email"),
                            phone=extracted.get("phone") or extracted.get("telephone"),
                            company=extracted.get("company") or extracted.get("entreprise"),
                            type=extracted.get("type", "particulier"),
                            notes=extracted.get("notes"),
                        )
                        db.add(c)
                        await db.commit()
                        await db.refresh(c)
                        reply = f"Client **{c.name}** ajouté ✓"
                        if c.company:
                            reply += f"\nEntreprise : {c.company}"
                        if c.email:
                            reply += f"\nEmail : {c.email}"
                        if c.phone:
                            reply += f"\nTél : {c.phone}"
                        data = {"client_id": str(c.id), "client_name": c.name}

        elif intent == "edit_client":
            name = extracted.get("name") or extracted.get("client_name") or extracted.get("nom")
            if not name:
                reply = "Quel client tu veux modifier ? Donne-moi son nom."
            else:
                from database import AsyncSessionLocal
                from models.client import Client
                from sqlalchemy import select as sa_sel
                async with AsyncSessionLocal() as db:
                    c = (await db.execute(sa_sel(Client).where(Client.name.ilike(f"%{name}%")))).scalar_one_or_none()
                    if not c:
                        reply = f"Aucun client trouvé pour « {name} ». Vérifie le nom."
                    else:
                        if extracted.get("email"):
                            c.email = extracted["email"]
                        if extracted.get("phone") or extracted.get("telephone"):
                            c.phone = extracted.get("phone") or extracted.get("telephone")
                        if extracted.get("company") or extracted.get("entreprise"):
                            c.company = extracted.get("company") or extracted.get("entreprise")
                        if extracted.get("notes"):
                            c.notes = extracted["notes"]
                        await db.commit()
                        reply = f"Client **{c.name}** mis à jour ✓"
                        data = {"client_id": str(c.id)}

        elif intent == "liste_clients":
            from database import AsyncSessionLocal
            from models.client import Client
            from sqlalchemy import select as sa_sel
            async with AsyncSessionLocal() as db:
                res = await db.execute(sa_sel(Client).order_by(Client.created_at.desc()))
                clients = res.scalars().all()
            if not clients:
                reply = "Aucun client enregistré."
            else:
                lines = [f"**{len(clients)} clients** :"]
                for c in clients:
                    line = f"• **{c.name}**"
                    if c.company:
                        line += f" — {c.company}"
                    if c.email:
                        line += f" — {c.email}"
                    lines.append(line)
                reply = "\n".join(lines)
            data = {"count": len(clients) if clients else 0}

        elif intent == "add_pricing":
            sname = extracted.get("service_name") or extracted.get("nom") or extracted.get("service")
            price = extracted.get("base_price") or extracted.get("prix")
            category = extracted.get("category") or extracted.get("categorie", "autre")
            unit = extracted.get("unit") or extracted.get("unite", "forfait")
            if not sname or not price:
                reply = "Précise le **nom du service**, son **prix** et sa **catégorie** (mariage, corporate, community_management, ads)."
            else:
                from database import AsyncSessionLocal
                from models.pricing import Pricing
                async with AsyncSessionLocal() as db:
                    p = Pricing(
                        service_name=sname,
                        category=category,
                        base_price=float(price),
                        unit=unit,
                        description=extracted.get("description"),
                    )
                    db.add(p)
                    await db.commit()
                    await db.refresh(p)
                    reply = f"Service **{p.service_name}** ajouté ✓\n{p.base_price:.0f}€ / {p.unit} — catégorie {p.category}"
                    data = {"pricing_id": str(p.id)}

        elif intent == "edit_pricing":
            sname = extracted.get("service_name") or extracted.get("service") or extracted.get("nom")
            if not sname:
                reply = "Quel service tu veux modifier ? Donne-moi son nom."
            else:
                from database import AsyncSessionLocal
                from models.pricing import Pricing
                from sqlalchemy import select as sa_sel
                async with AsyncSessionLocal() as db:
                    p = (await db.execute(sa_sel(Pricing).where(Pricing.service_name.ilike(f"%{sname}%")))).scalar_one_or_none()
                    if not p:
                        reply = f"Aucun service trouvé pour « {sname} »."
                    else:
                        if extracted.get("base_price") or extracted.get("prix"):
                            p.base_price = float(extracted.get("base_price") or extracted.get("prix"))
                        if extracted.get("unit") or extracted.get("unite"):
                            p.unit = extracted.get("unit") or extracted.get("unite")
                        if extracted.get("description"):
                            p.description = extracted["description"]
                        await db.commit()
                        reply = f"Service **{p.service_name}** mis à jour ✓\nNouveau prix : {p.base_price:.0f}€ / {p.unit}"
                        data = {"pricing_id": str(p.id)}

        elif intent == "delete_pricing":
            sname = extracted.get("service_name") or extracted.get("service") or extracted.get("nom")
            if not sname:
                reply = "Quel service tu veux supprimer ?"
            else:
                from database import AsyncSessionLocal
                from models.pricing import Pricing
                from sqlalchemy import select as sa_sel
                async with AsyncSessionLocal() as db:
                    p = (await db.execute(sa_sel(Pricing).where(Pricing.service_name.ilike(f"%{sname}%")))).scalar_one_or_none()
                    if not p:
                        reply = f"Aucun service trouvé pour « {sname} »."
                    else:
                        name_deleted = p.service_name
                        await db.delete(p)
                        await db.commit()
                        reply = f"Service **{name_deleted}** supprimé ✓"

        elif intent == "rapport":
            from database import AsyncSessionLocal
            from models.quote import Quote
            from models.invoice import Invoice
            from models.task_log import TaskLog
            from sqlalchemy import select as sa_sel, func
            import datetime
            async with AsyncSessionLocal() as db:
                now = datetime.datetime.utcnow()
                month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

                # CA encaissé ce mois
                ca_res = await db.execute(
                    sa_sel(func.sum(Invoice.total_ttc))
                    .where(Invoice.status == "paid")
                    .where(Invoice.paid_at >= month_start)
                )
                ca_mois = float(ca_res.scalar() or 0)

                # CA total
                ca_total_res = await db.execute(
                    sa_sel(func.sum(Invoice.total_ttc)).where(Invoice.status == "paid")
                )
                ca_total = float(ca_total_res.scalar() or 0)

                # Devis en attente
                pending_q = (await db.execute(sa_sel(func.count(Quote.id)).where(Quote.status == "draft"))).scalar() or 0
                # Factures non payées
                pending_i = (await db.execute(sa_sel(func.count(Invoice.id)).where(Invoice.status == "pending"))).scalar() or 0
                # Derniers logs
                logs_res = await db.execute(sa_sel(TaskLog).order_by(TaskLog.created_at.desc()).limit(5))
                recent_logs = logs_res.scalars().all()

            lines = [
                "**Rapport KBH Agency**\n",
                f"**CA encaissé ce mois :** {ca_mois:,.0f}€ TTC",
                f"**CA total :** {ca_total:,.0f}€ TTC",
                f"**Devis en attente :** {pending_q}",
                f"**Factures non payées :** {pending_i}",
                "\n**Activité récente :**",
            ]
            for l in recent_logs:
                ts = l.created_at.strftime("%d/%m %H:%M") if l.created_at else ""
                status_icon = "✓" if l.status == "success" else "✗"
                lines.append(f"  {status_icon} [{l.agent}] {l.action} — {ts}")
            reply = "\n".join(lines)
            data = {"ca_mois": ca_mois, "ca_total": ca_total, "pending_quotes": pending_q, "pending_invoices": pending_i}

        elif intent == "status":
            reply = "**Statut des agents KBH :**\n✓ Orchestrateur — Opérationnel\n✓ Agent Commercial — Opérationnel\n✓ Agent Drive — Opérationnel\n✓ Agent Social — Opérationnel"

        else:
            from services.claude_service import ask_claude
            HELP_SYSTEM = """Tu es l'orchestrateur KBH. Tu gères une agence photo/vidéo/CM.
Tu peux : ajouter/modifier des clients, ajouter/modifier des tarifs, générer des rapports, lister les clients.
Réponds brièvement en français et propose ce que tu peux faire."""
            reply = await ask_claude(HELP_SYSTEM, req.message)

    else:
        reply = f"J'ai analysé ta demande et l'ai routée vers l'agent **{agent}**. Précise ce que tu souhaites faire."

    session_id = await _save_messages(session_id, user, req.message, reply, agent, intent, data)
    return {"reply": reply, "agent": agent, "intent": intent, "data": data, "session_id": session_id}


@router.post("/drive/classify")
async def trigger_classify():
    """Déclenche manuellement le classement Drive depuis le dashboard."""
    from agents.drive_agent import handle_classement
    result = await handle_classement(discord_user="dashboard", triggered_by="dashboard")
    return result


@router.get("/drive/folders")
async def list_drive_folders():
    """Retourne les liens vers les dossiers principaux Google Drive."""
    import asyncio
    from config import settings

    root_id = settings.google_drive_root_folder_id
    if not root_id:
        return {"available": False, "folders": []}

    def _url(fid: str) -> str:
        return f"https://drive.google.com/drive/folders/{fid}"

    def _fetch_folders():
        from services.drive_service import _build_service, _find_folder_id
        import datetime

        service = _build_service()
        year = str(datetime.datetime.now().year)

        folders = [{"label": "KBH (racine)", "url": _url(root_id), "id": root_id}]

        aclasser_id = _find_folder_id(service, "À_Classer", root_id)
        if aclasser_id:
            folders.append({"label": "À_Classer", "url": _url(aclasser_id), "id": aclasser_id})

        aposter_id = _find_folder_id(service, "À_Poster", root_id)
        if aposter_id:
            folders.append({"label": "À_Poster", "url": _url(aposter_id), "id": aposter_id})

        devis_id = _find_folder_id(service, "Devis", root_id)
        if devis_id:
            folders.append({"label": "Devis", "url": _url(devis_id), "id": devis_id})
            year_id = _find_folder_id(service, year, devis_id)
            if year_id:
                folders.append({"label": f"Devis / {year}", "url": _url(year_id), "id": year_id})

        factures_id = _find_folder_id(service, "Factures", root_id)
        if factures_id:
            folders.append({"label": "Factures", "url": _url(factures_id), "id": factures_id})
            year_id = _find_folder_id(service, year, factures_id)
            if year_id:
                folders.append({"label": f"Factures / {year}", "url": _url(year_id), "id": year_id})

        return folders

    try:
        folders = await asyncio.to_thread(_fetch_folders)
        return {"available": True, "folders": folders}
    except Exception as e:
        return {"available": False, "folders": [], "error": str(e)}


class SocialDriveScanRequest(BaseModel):
    client_name: str = "KBH"


@router.post("/social/scan-drive")
async def scan_drive_for_posts(req: SocialDriveScanRequest):
    """
    Scanne KBH/À_Poster/ sur Drive, génère les captions et programme les posts sur Metricool.
    Convention : déposer les vidéos nommées '{plateforme}_{description}.mp4'
    Ex: instagram_mariage_automne.mp4 · tiktok_corporate_event.mp4
    """
    from agents.social_agent import handle_auto_post_from_drive
    result = await handle_auto_post_from_drive(
        client_name=req.client_name,
        discord_user="dashboard",
    )
    return result
