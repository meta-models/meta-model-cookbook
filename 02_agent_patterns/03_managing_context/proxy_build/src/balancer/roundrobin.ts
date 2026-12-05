// Copyright (c) Meta Platforms, Inc. and affiliates.
// All rights reserved.
//
// This source code is licensed under the license found in the
// LICENSE file in the root directory of this source tree.

import type { Node } from "../pool.js";
import type { Balancer, BalancerContext } from "./types.js";

export class RoundRobinBalancer implements Balancer {
  private idx = 0;
  async select(nodes: Node[], ctx?: BalancerContext): Promise<Node | null> {
    ctx?.signal?.throwIfAborted();
    if (nodes.length === 0) return null;
    const b = nodes[this.idx % nodes.length];
    this.idx = (this.idx + 1) % nodes.length;
    return b;
  }
}
