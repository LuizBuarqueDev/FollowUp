WITH default_body (body) AS (
    VALUES ($message$Olá, tudo bem?

Gostaria de saber se ainda tem interesse em dar continuidade à nossa negociação.

Fico à disposição!$message$)
), current_default AS (
    SELECT settings.followup_template_id
    FROM global_settings settings
    JOIN message_templates template ON template.id = settings.followup_template_id
    CROSS JOIN default_body
    WHERE settings.singleton AND template.admin_id IS NULL AND template.body <> default_body.body
    FOR UPDATE OF settings
), new_template AS (
    INSERT INTO message_templates (body)
    SELECT default_body.body FROM default_body CROSS JOIN current_default
    RETURNING id
)
UPDATE global_settings settings
SET followup_template_id = new_template.id
FROM new_template, current_default
WHERE settings.singleton AND settings.followup_template_id = current_default.followup_template_id;
