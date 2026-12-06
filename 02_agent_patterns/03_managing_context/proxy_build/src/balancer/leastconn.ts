// Copyright (c) Meta Platforms, Inc. and affiliates.
// All rights reserved.
//
// This source code is licensed under the license found in the
// LICENSE file in the root directory of this source tree.

import type { Node } from "../pool.js";
import type { Balancer, BalancerContext } from "./types.js";

export class LeastConnectionsBalancer implements Balancer {
  async select(nodes: Node[], ctx?: BalancerContext): Promise<Node | null> {
    ctx?.signal?.throwIfAborted();
    if (nodes.length === 0) return null;
    let best = nodes[0];
    for (const b of nodes) {
      if (b.activeConnections < best.activeConnections) best = b;
    }
    return best;
  }
}
