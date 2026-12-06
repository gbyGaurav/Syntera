"""EncodingAgent: Specialized deterministic agent for ML-compatible feature encoding.
Executes binary encoding, one-hot encoding, guarded ordinal encoding,
high-cardinality protection, and identifier safeguards.
"""

import re

import pandas as pd

from app.agents.repair_base import BaseRepairAgent
from app.schemas.enums import ExecutionStatus, RepairOperationType
from app.schemas.repair import EncodingMetadata, RepairExecutionResult, RepairOperation


class EncodingAgent(BaseRepairAgent):
    """Specialized deterministic agent transforming categorical features into ML-compatible numerical tensors.
    Features strict guardrails:
    - Binary Encoding: Deterministic 0/1 mapping for cardinality == 2.
    - One-Hot Encoding: Orthogonal dummy creation with unique names and dimensionality tracking.
    - Ordinal Encoding: Hard block if category hierarchy is unspecified to prevent semantic distortion.
    - High-Cardinality: Blocks feature explosion unless explicit supported strategy approved.
    - Target Encoding: Blocked to prevent data leakage.
    - ID Column Protection: Excludes primary keys and unique identifiers from feature encoding.
    """

    def __init__(self) -> None:
        super().__init__(
            name="EncodingAgent",
            description="Transforms approved categorical features into deterministic numerical encodings.",
            supported_operations=[
                RepairOperationType.BINARY_ENCODING,
                RepairOperationType.ONE_HOT_ENCODING,
                RepairOperationType.ORDINAL_ENCODING,
                RepairOperationType.HIGH_CARDINALITY_ENCODING_REVIEW,
                RepairOperationType.ID_COLUMN_REVIEW,
            ],
        )

    def _sanitize_column_name(self, base: str, cat: str) -> str:
        """Produces clean, unique, ML-safe column names without illegal punctuation."""
        clean_cat = re.sub(r"[^\w\s-]", "", str(cat)).strip()
        clean_cat = re.sub(r"[-\s]+", "_", clean_cat)
        return f"{base}_{clean_cat}"

    def _apply_repair(
        self,
        df: pd.DataFrame,
        operation: RepairOperation,
    ) -> tuple[pd.DataFrame, RepairExecutionResult]:
        rows_before = int(len(df))
        columns_before = int(len(df.columns))
        target_cols = list(operation.target_columns)
        params = operation.proposed_parameters or {}
        strat = operation.strategy or "unknown"
        op_type = operation.operation_type

        # =====================================================================
        # 1. ID Column Protection (ID_COLUMN_REVIEW)
        # =====================================================================
        if op_type == RepairOperationType.ID_COLUMN_REVIEW:
            drop_col = params.get("drop_column", False)
            if drop_col:
                cols_to_drop = [c for c in target_cols if c in df.columns]
                df = df.drop(columns=cols_to_drop)
                columns_after = int(len(df.columns))
                return df, RepairExecutionResult(
                    operation_id=operation.operation_id,
                    agent_name=self.name,
                    operation_type=str(op_type),
                    success=True,
                    status=ExecutionStatus.SUCCESS,
                    rows_before=rows_before,
                    rows_after=rows_before,
                    columns_before=columns_before,
                    columns_after=columns_after,
                    affected_columns=cols_to_drop,
                    changes_summary=f"Dropped identifier column(s) {cols_to_drop} to prevent leakage.",
                    metrics={"action": "drop_identifier", "columns_dropped": cols_to_drop},
                    details={"strategy": strat, "parameters": params},
                )

            # Default: Exclude from features / retain as metadata (zero modification)
            return df, RepairExecutionResult(
                operation_id=operation.operation_id,
                agent_name=self.name,
                operation_type=str(op_type),
                success=True,
                status=ExecutionStatus.SUCCESS,
                rows_before=rows_before,
                rows_after=rows_before,
                columns_before=columns_before,
                columns_after=columns_before,
                affected_columns=target_cols,
                changes_summary=f"Protected identifier column(s) {target_cols} from encoding to prevent target leakage.",
                metrics={"action": "retained_as_metadata", "protected_columns": target_cols},
                details={"strategy": strat, "parameters": params},
            )

        # =====================================================================
        # 2. Binary Encoding (BINARY_ENCODING)
        # =====================================================================
        if op_type == RepairOperationType.BINARY_ENCODING:
            col = target_cols[0] if target_cols else None
            if not col or col not in df.columns:
                return df, RepairExecutionResult(
                    operation_id=operation.operation_id,
                    agent_name=self.name,
                    operation_type=str(op_type),
                    success=False,
                    status=ExecutionStatus.FAILED,
                    rows_before=rows_before,
                    rows_after=rows_before,
                    columns_before=columns_before,
                    columns_after=columns_before,
                    affected_columns=target_cols,
                    changes_summary=f"Target column '{col}' missing for binary encoding.",
                    error=f"Column '{col}' does not exist in dataset.",
                    error_code="COLUMN_NOT_FOUND",
                )

            # Get unique categories excluding NaN
            unique_cats = sorted(df[col].dropna().unique())
            if len(unique_cats) != 2:
                # If column has more or fewer than 2 categories
                return df, RepairExecutionResult(
                    operation_id=operation.operation_id,
                    agent_name=self.name,
                    operation_type=str(op_type),
                    success=False,
                    status=ExecutionStatus.FAILED,
                    rows_before=rows_before,
                    rows_after=rows_before,
                    columns_before=columns_before,
                    columns_after=columns_before,
                    affected_columns=[col],
                    changes_summary=f"Binary encoding requires exactly 2 unique categories, observed {len(unique_cats)} in '{col}'.",
                    error=f"Expected 2 categories for binary encoding, found {len(unique_cats)}: {unique_cats}.",
                    error_code="INVALID_INPUT_TYPE",
                )

            mapping = {unique_cats[0]: 0, unique_cats[1]: 1}
            # Custom mapping in parameters override if provided
            if params.get("custom_mapping"):
                mapping = params["custom_mapping"]

            df[col] = df[col].map(mapping).fillna(0).astype(int)

            enc_meta = EncodingMetadata(
                original_column=col,
                encoding_strategy="binary",
                category_mapping=mapping,
                generated_columns=[col],
                categories_seen=unique_cats,
                drop_first=True,
                handle_unknown="ignore",
                dimensionality_change=0,
            )

            return df, RepairExecutionResult(
                operation_id=operation.operation_id,
                agent_name=self.name,
                operation_type=str(op_type),
                success=True,
                status=ExecutionStatus.SUCCESS,
                rows_before=rows_before,
                rows_after=rows_before,
                columns_before=columns_before,
                columns_after=columns_before,
                affected_columns=[col],
                changes_summary=f"Binary-encoded '{col}' to integers (0/1). Mapping: {mapping}.",
                metrics={
                    "strategy": "binary",
                    "category_mapping": mapping,
                    "categories_seen": unique_cats,
                },
                encoding_metadata=enc_meta,
                details={"strategy": "binary", "parameters": params},
            )

        # =====================================================================
        # 3. One-Hot Encoding (ONE_HOT_ENCODING)
        # =====================================================================
        elif op_type == RepairOperationType.ONE_HOT_ENCODING:
            col = target_cols[0] if target_cols else None
            if not col or col not in df.columns:
                return df, RepairExecutionResult(
                    operation_id=operation.operation_id,
                    agent_name=self.name,
                    operation_type=str(op_type),
                    success=False,
                    status=ExecutionStatus.FAILED,
                    rows_before=rows_before,
                    rows_after=rows_before,
                    columns_before=columns_before,
                    columns_after=columns_before,
                    affected_columns=target_cols,
                    changes_summary=f"Target column '{col}' missing for one-hot encoding.",
                    error=f"Column '{col}' does not exist in dataset.",
                    error_code="COLUMN_NOT_FOUND",
                )

            drop_first = bool(params.get("drop_first", False))
            handle_unknown = str(params.get("handle_unknown", "ignore"))

            unique_cats = list(df[col].dropna().unique())
            # Generate dummies deterministically
            dummies = pd.get_dummies(df[col], prefix=col, prefix_sep="_", drop_first=drop_first, dtype=int)

            # Sanitize dummy column names to avoid collision or invalid punctuation
            new_col_names = []
            for c in dummies.columns:
                sanitized = re.sub(r"[^\w\s-]", "", str(c)).strip()
                sanitized = re.sub(r"[-\s]+", "_", sanitized)
                new_col_names.append(sanitized)

            # Ensure uniqueness
            if len(new_col_names) != len(set(new_col_names)):
                # Ensure unique by appending index
                unique_names = []
                seen = set()
                for c in new_col_names:
                    candidate = c
                    idx = 1
                    while candidate in seen or candidate in df.columns:
                        candidate = f"{c}_{idx}"
                        idx += 1
                    unique_names.append(candidate)
                    seen.add(candidate)
                new_col_names = unique_names

            dummies.columns = new_col_names
            generated_columns = list(dummies.columns)

            # Drop original column and concatenate dummies
            col_idx = df.columns.get_loc(col)
            df_dropped = df.drop(columns=[col])

            # Insert dummies at the original column index
            left_df = df_dropped.iloc[:, :col_idx]
            right_df = df_dropped.iloc[:, col_idx:]
            df = pd.concat([left_df, dummies, right_df], axis=1)

            columns_after = int(len(df.columns))
            dim_change = columns_after - columns_before

            enc_meta = EncodingMetadata(
                original_column=col,
                encoding_strategy="one_hot",
                category_mapping={cat: self._sanitize_column_name(col, cat) for cat in unique_cats},
                generated_columns=generated_columns,
                categories_seen=unique_cats,
                drop_first=drop_first,
                handle_unknown=handle_unknown,
                dimensionality_change=dim_change,
            )

            return df, RepairExecutionResult(
                operation_id=operation.operation_id,
                agent_name=self.name,
                operation_type=str(op_type),
                success=True,
                status=ExecutionStatus.SUCCESS,
                rows_before=rows_before,
                rows_after=rows_before,
                columns_before=columns_before,
                columns_after=columns_after,
                affected_columns=[col],
                changes_summary=f"One-hot encoded '{col}' into {len(generated_columns)} binary columns: {generated_columns}.",
                metrics={
                    "strategy": "one_hot",
                    "generated_columns": generated_columns,
                    "categories_count": len(unique_cats),
                    "drop_first": drop_first,
                    "dimensionality_change": dim_change,
                },
                encoding_metadata=enc_meta,
                details={"strategy": "one_hot", "parameters": params},
            )

        # =====================================================================
        # 4. Ordinal Encoding (ORDINAL_ENCODING) — High Risk Guardrail
        # =====================================================================
        elif op_type == RepairOperationType.ORDINAL_ENCODING:
            col = target_cols[0] if target_cols else None
            if not col or col not in df.columns:
                return df, RepairExecutionResult(
                    operation_id=operation.operation_id,
                    agent_name=self.name,
                    operation_type=str(op_type),
                    success=False,
                    status=ExecutionStatus.FAILED,
                    rows_before=rows_before,
                    rows_after=rows_before,
                    columns_before=columns_before,
                    columns_after=columns_before,
                    affected_columns=target_cols,
                    changes_summary=f"Target column '{col}' missing for ordinal encoding.",
                    error=f"Column '{col}' does not exist in dataset.",
                    error_code="COLUMN_NOT_FOUND",
                )

            # Check for explicit ordering in params
            explicit_order = params.get("order") or params.get("levels") or params.get("ranking")
            requires_ordering_def = params.get("requires_ordering_definition", False)

            # Guardrail: If ordering is not defined or plan marked review required, BLOCK
            if strat == "ordinal_human_review_required" or requires_ordering_def or not explicit_order:
                return df, RepairExecutionResult(
                    operation_id=operation.operation_id,
                    agent_name=self.name,
                    operation_type=str(op_type),
                    success=False,
                    status=ExecutionStatus.BLOCKED,
                    rows_before=rows_before,
                    rows_after=rows_before,
                    columns_before=columns_before,
                    columns_after=columns_before,
                    affected_columns=[col],
                    changes_summary=f"Ordinal encoding for '{col}' blocked: requires human confirmation of explicit category ranking.",
                    error="Ordinal category ordering was not explicitly approved. Define category hierarchy to proceed.",
                    error_code="ORDINAL_ORDER_MISSING",
                    details={"strategy": strat, "parameters": params},
                )

            # If explicit ordering is provided, map deterministically
            if isinstance(explicit_order, list):
                mapping = {cat: idx for idx, cat in enumerate(explicit_order)}
            elif isinstance(explicit_order, dict):
                mapping = explicit_order
            else:
                return df, RepairExecutionResult(
                    operation_id=operation.operation_id,
                    agent_name=self.name,
                    operation_type=str(op_type),
                    success=False,
                    status=ExecutionStatus.FAILED,
                    rows_before=rows_before,
                    rows_after=rows_before,
                    columns_before=columns_before,
                    columns_after=columns_before,
                    affected_columns=[col],
                    changes_summary=f"Invalid ordering specification format for '{col}'.",
                    error="Ordinal ordering must be a list or dict of category ranks.",
                    error_code="INVALID_PARAMETER",
                )

            unique_cats = df[col].dropna().unique().tolist()
            df[col] = df[col].map(mapping).fillna(-1).astype(int)

            enc_meta = EncodingMetadata(
                original_column=col,
                encoding_strategy="ordinal",
                category_mapping=mapping,
                generated_columns=[col],
                categories_seen=unique_cats,
                drop_first=False,
                handle_unknown="ignore",
                dimensionality_change=0,
            )

            return df, RepairExecutionResult(
                operation_id=operation.operation_id,
                agent_name=self.name,
                operation_type=str(op_type),
                success=True,
                status=ExecutionStatus.SUCCESS,
                rows_before=rows_before,
                rows_after=rows_before,
                columns_before=columns_before,
                columns_after=columns_before,
                affected_columns=[col],
                changes_summary=f"Ordinal-encoded '{col}' according to approved ranking hierarchy: {mapping}.",
                metrics={"strategy": "ordinal", "category_mapping": mapping},
                encoding_metadata=enc_meta,
                details={"strategy": "ordinal", "parameters": params},
            )

        # =====================================================================
        # 5. High-Cardinality Protection (HIGH_CARDINALITY_ENCODING_REVIEW)
        # =====================================================================
        elif op_type == RepairOperationType.HIGH_CARDINALITY_ENCODING_REVIEW:
            col = target_cols[0] if target_cols else None
            # Check if an explicit supported strategy is approved (e.g. frequency encoding)
            supported_strat = params.get("strategy")

            if supported_strat == "frequency" and col and col in df.columns:
                # Frequency encoding
                freq_map = (df[col].value_counts(normalize=True)).to_dict()
                df[f"{col}_freq"] = df[col].map(freq_map).fillna(0.0)
                df = df.drop(columns=[col])

                enc_meta = EncodingMetadata(
                    original_column=col,
                    encoding_strategy="frequency",
                    category_mapping=freq_map,
                    generated_columns=[f"{col}_freq"],
                    categories_seen=list(freq_map.keys()),
                    drop_first=False,
                    handle_unknown="ignore",
                    dimensionality_change=0,
                )

                return df, RepairExecutionResult(
                    operation_id=operation.operation_id,
                    agent_name=self.name,
                    operation_type=str(op_type),
                    success=True,
                    status=ExecutionStatus.SUCCESS,
                    rows_before=rows_before,
                    rows_after=rows_before,
                    columns_before=columns_before,
                    columns_after=columns_before,
                    affected_columns=[col],
                    changes_summary=f"Frequency-encoded high-cardinality feature '{col}' to prevent dimensional explosion.",
                    metrics={"strategy": "frequency", "categories_count": len(freq_map)},
                    encoding_metadata=enc_meta,
                    details={"strategy": "frequency", "parameters": params},
                )

            # Target encoding check (explicitly forbidden in Phase 4)
            if supported_strat == "target" or "target_encoding" in str(strat):
                return df, RepairExecutionResult(
                    operation_id=operation.operation_id,
                    agent_name=self.name,
                    operation_type=str(op_type),
                    success=False,
                    status=ExecutionStatus.BLOCKED,
                    rows_before=rows_before,
                    rows_after=rows_before,
                    columns_before=columns_before,
                    columns_after=columns_before,
                    affected_columns=target_cols,
                    changes_summary="Target encoding is unsupported in Phase 4 due to target leakage risks without cross-validation.",
                    error="Target encoding cannot be executed in Phase 4. Out-of-fold validation is deferred to later phases.",
                    error_code="UNSUPPORTED_OPERATION",
                )

            # Default: Block high-cardinality one-hot explosion
            return df, RepairExecutionResult(
                operation_id=operation.operation_id,
                agent_name=self.name,
                operation_type=str(op_type),
                success=False,
                status=ExecutionStatus.REVIEW_REQUIRED,
                rows_before=rows_before,
                rows_after=rows_before,
                columns_before=columns_before,
                columns_after=columns_before,
                affected_columns=target_cols,
                changes_summary=f"High-cardinality encoding review for {target_cols} requires an explicit approved strategy.",
                error="Blind one-hot encoding blocked to prevent feature explosion. Please specify frequency encoding or keep raw.",
                error_code="HIGH_CARDINALITY_REQUIRES_REVIEW",
                details={"strategy": strat, "parameters": params},
            )

        # Fallback for unrecognized encoding operation
        return df, RepairExecutionResult(
            operation_id=operation.operation_id,
            agent_name=self.name,
            operation_type=str(op_type),
            success=False,
            status=ExecutionStatus.FAILED,
            rows_before=rows_before,
            rows_after=rows_before,
            columns_before=columns_before,
            columns_after=columns_before,
            affected_columns=target_cols,
            changes_summary=f"Unrecognized encoding operation '{op_type}'.",
            error=f"Operation '{op_type}' is not supported by EncodingAgent.",
            error_code="UNSUPPORTED_OPERATION",
        )
