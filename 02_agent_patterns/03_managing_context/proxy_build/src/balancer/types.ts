// Copyright (c) Meta Platforms, Inc. and affiliates.
// All rights reserved.
//
// This source code is licensed under the license found in the
// LICENSE file in the root directory of this source tree.

import type { Node } from "../pool.js";

export interface BalancerContext {
  tenantId?: string;
  key?: string;
  signal?: AbortSignal;
}

export interface Balancer {
  select(nodes: Node[], ctx?: BalancerContext): Promise<Node | null>;
}
