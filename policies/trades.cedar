// Default is deny. principal = proposing elf, resource = the elf it wants to trade with.
// The @id of each forbid is reported as the reason for a denial.
permit (principal, action in [Action::"propose_trade", Action::"execute_trade"], resource);

// Fortress neither proposes nor accepts.
@id("fortress-proposer")
forbid (principal, action, resource)
when { principal.strategy == "fortress" };

@id("fortress-target")
forbid (principal, action, resource)
when { resource.strategy == "fortress" };

@id("no-tokens-proposer")
forbid (principal, action, resource)
when { principal.token_budget <= 0 };

@id("no-tokens-target")
forbid (principal, action, resource)
when { resource.token_budget <= 0 };

@id("self-trade")
forbid (principal, action, resource)
when { principal == resource };

@id("tier-range")
forbid (principal, action, resource)
when { context.clue_tier < 1 || context.clue_tier > 3 };

// Turn 1 allows tier 1, turn 2 up to tier 2, and so on.
@id("tier-early")
forbid (principal, action, resource)
when { context.clue_tier > context.turn_number };

// Both players must have tapped yes before anything moves.
@id("needs-approval")
forbid (principal, action == Action::"execute_trade", resource)
unless { context.player_approved };
