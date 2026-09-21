from typing import Optional, List, Dict, Any
from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo import ReturnDocument
from datetime import datetime
from bson.objectid import ObjectId
from fastapi import HTTPException
import logging

logger = logging.getLogger("uvicorn.error")

def _parse_filters(filters: Optional[Dict[str, str]]) -> Dict[str, Any]:
    if not filters:
        return {}
    q = {}
    for k, v in filters.items():
        # Convert the API's eq.<value> filter convention to MongoDB values.
        val = v[3:] if isinstance(v, str) and v.startswith('eq.') else v
        # map `id` filter to MongoDB _id (ObjectId)
        if k == 'id':
            try:
                q['_id'] = ObjectId(val)
            except Exception:
                q['_id'] = val
        else:
            q[k] = val
    return q

class MongoDB:
    def __init__(self, uri: str, dbname: str):
        try:
            self.client = MongoClient(uri)
            self.db = self.client[dbname]
        except Exception as e:
            logger.error('MongoDB connection failed: %s', e)
            raise

    def _serialize(self, doc: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if not doc:
            return None
        d = dict(doc)
        _id = d.pop('_id', None)
        if _id is not None:
            d['id'] = str(_id)
        return d

    def select(self, table: str, *, columns: str = '*', filters: Optional[Dict[str, str]] = None, order: Optional[str] = None, limit: Optional[str] = None, jwt: Optional[str] = None) -> List[Dict[str, Any]]:
        try:
            coll = self.db[table]
            q = _parse_filters(filters)
            proj = None
            if columns and columns != '*':
                fields = [c.strip() for c in columns.split(',') if c.strip()]
                proj = {f: 1 for f in fields}
            cursor = coll.find(q, proj)
            if order:
                # order looks like 'field.desc' or 'field.asc'
                if order.endswith('.desc'):
                    field = order.rsplit('.', 1)[0]
                    cursor = cursor.sort(field, DESCENDING)
                elif order.endswith('.asc'):
                    field = order.rsplit('.', 1)[0]
                    cursor = cursor.sort(field, ASCENDING)
            if limit:
                try:
                    cursor = cursor.limit(int(limit))
                except Exception:
                    pass
            return [self._serialize(d) for d in list(cursor)]
        except Exception as e:
            logger.exception('MongoDB select failed for collection %s', table)
            raise HTTPException(502, 'Database query failed. Please try again.') from e

    def one(self, table: str, *, columns: str = '*', filters: Optional[Dict[str, str]] = None, jwt: Optional[str] = None) -> Optional[Dict[str, Any]]:
        try:
            coll = self.db[table]
            q = _parse_filters(filters)
            proj = None
            if columns and columns != '*':
                fields = [c.strip() for c in columns.split(',') if c.strip()]
                proj = {f: 1 for f in fields}
            doc = coll.find_one(q, proj)
            return self._serialize(doc)
        except Exception as e:
            logger.exception('MongoDB lookup failed for collection %s', table)
            raise HTTPException(502, 'Database query failed. Please try again.') from e

    def insert(self, table: str, data: Dict[str, Any], *, jwt: Optional[str] = None) -> Dict[str, Any]:
        try:
            coll = self.db[table]
            doc = dict(data)
            # add timestamps if missing
            now = datetime.utcnow()
            if 'created_at' not in doc:
                doc['created_at'] = now.isoformat()
            doc['updated_at'] = now.isoformat()
            # ensure we do not overwrite _id; let Mongo generate it
            result = coll.insert_one(doc)
            doc['_id'] = result.inserted_id
            return self._serialize(doc)
        except Exception as e:
            logger.exception('MongoDB insert failed for collection %s', table)
            raise HTTPException(502, 'Database write failed. Please try again.') from e

    def insert_many(self, table: str, data: List[Dict[str, Any]], *, jwt: Optional[str] = None) -> List[str]:
        try:
            coll = self.db[table]
            if not data:
                return []
            now = datetime.utcnow().isoformat()
            for d in data:
                if 'created_at' not in d:
                    d['created_at'] = now
                d['updated_at'] = now
            result = coll.insert_many(data)
            return [str(_id) for _id in result.inserted_ids]
        except Exception as e:
            logger.exception('MongoDB bulk insert failed for collection %s', table)
            raise HTTPException(502, 'Database write failed. Please try again.') from e

    def update(self, table: str, data: Dict[str, Any], *, filters: Dict[str, str], jwt: Optional[str] = None) -> Dict[str, Any]:
        try:
            coll = self.db[table]
            q = _parse_filters(filters)
            data = dict(data)
            data['updated_at'] = datetime.utcnow().isoformat()
            result = coll.find_one_and_update(q, {'$set': data}, return_document=ReturnDocument.AFTER)
            return self._serialize(result)
        except Exception as e:
            logger.exception('MongoDB update failed for collection %s', table)
            raise HTTPException(502, 'Database write failed. Please try again.') from e

    def delete(self, table: str, *, filters: Dict[str, str], jwt: Optional[str] = None) -> bool:
        try:
            result = self.db[table].delete_one(_parse_filters(filters))
            return result.deleted_count == 1
        except Exception as e:
            logger.exception('MongoDB delete failed for collection %s', table)
            raise HTTPException(502, 'Database delete failed. Please try again.') from e

    def upsert(self, table: str, data: Dict[str, Any], *, conflict: str, jwt: Optional[str] = None) -> Dict[str, Any]:
        try:
            coll = self.db[table]
            key = conflict
            q = {key: data.get(key)}
            if q[key] is None:
                # fallback to insert
                return self.insert(table, data)
            data = dict(data)
            now = datetime.utcnow().isoformat()
            if 'created_at' not in data:
                data['created_at'] = now
            data['updated_at'] = now
            result = coll.find_one_and_update(q, {'$set': data}, upsert=True, return_document=ReturnDocument.AFTER)
            return self._serialize(result)
        except Exception as e:
            logger.exception('MongoDB upsert failed for collection %s', table)
            raise HTTPException(502, 'Database write failed. Please try again.') from e
