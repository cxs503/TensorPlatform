"""Explicitly enabled shared access for the isolated Kunlun deployment."""
import os

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from database.config import get_db
from utils.jwt_utils import create_token_pair

router = APIRouter()


@router.post('/auth/auto-login', include_in_schema=False)
def auto_login(response: Response, db: Session = Depends(get_db)):
    response.headers['Cache-Control'] = 'no-store'
    if os.getenv('TP_AUTO_LOGIN', '0') != '1':
        raise HTTPException(404, '免登录未启用')
    # The server selects an existing account. Request data cannot select a role
    # or identity, and downstream authorization still reads the account from DB.
    username = os.getenv('TP_AUTO_LOGIN_USER', 'viewer')
    user = db.execute(text('''
        SELECT id, username, role, organization_id FROM users
        WHERE username=:username AND is_active=1
    '''), {'username': username}).mappings().first()
    if not user:
        raise HTTPException(503, '免登录账号不可用')
    if str(user['role']).upper() not in {'VIEWER', 'ADMIN', 'MANAGER', 'ENGINEER'}:
        raise HTTPException(503, '免登录账号角色不支持网页访问')
    tokens = create_token_pair({'sub': user['username'], 'user_id': user['id'],
                                'role': user['role'], 'auto': True})
    return {**tokens, 'auto': True, 'user': {
        **dict(user), 'auto_login': True,
        'is_admin': str(user['role']).upper() == 'ADMIN',
    }}
