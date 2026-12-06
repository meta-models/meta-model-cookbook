# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

"""Perigord API gateway request handler."""

from auth import authenticate


def handle(request):
    """Handle one request dict {headers, path}. 401 if unauthenticated."""
    identity = authenticate(request.get("headers", {}))
    if identity is None:
        return {"status": 401, "body": "unauthenticated"}
    return {"status": 200, "body": f"hello {identity} -> {request.get('path', '/')}"}
