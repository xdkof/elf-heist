// Default is deny. principal = proposing elf, resource = the elf it wants to trade with.
permit (principal, action in [Action::"propose_trade", Action::"execute_trade"], resource);

// Fortress neither proposes nor accepts.
forbid (principal, action, resource)
when { principal.strategy == "fortress" || resource.strategy == "fortress" };

forbid (principal, action, resource)
when { principal.token_budget <= 0 || resource.token_budget <= 0 };

// Turn 1 allows tier 1, turn 2 up to tier 2, and so on.
forbid (principal, action, resource)
when { context.clue_tier > context.turn_number };

// Both players must have tapped yes before anything moves.
forbid (principal, action == Action::"execute_trade", resource)
unless { context.player_approved };
