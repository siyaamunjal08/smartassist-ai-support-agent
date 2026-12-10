# Azure setup for SmartAssist AI

This guide documents the planned Azure configuration for the SmartAssist AI MVP. It is written for a developer working with a pre-deployed model in Microsoft Foundry and uses placeholders only. Do not place secrets, access tokens, or tenant-specific identifiers in this repository.

## What you need

- An Azure subscription that can create or access a Microsoft Foundry project.
- A Foundry project that already exists.
- A deployed model inside that project.
- Permission to sign in with Microsoft Entra ID.
- A local Python environment with the app installed.

## Required environment variables

Set these locally in PowerShell or in an ignored `.env` file:

```powershell
$env:FOUNDRY_PROJECT_ENDPOINT = "https://<your-foundry-project>.services.ai.azure.com/api/projects/<project-name>"
$env:FOUNDRY_DEPLOYMENT_NAME = "<your-deployment-name>"
```

These names match the application configuration used by the backend adapter and are intentionally generic. Use the endpoint for your Foundry project and the exact deployment name you created in Azure.

## Authentication approach

The MVP is designed to use local Azure sign-in rather than a hard-coded key.

1. Sign in locally with Azure CLI or another Entra-supported developer flow.
2. Let `DefaultAzureCredential` pick up the signed-in identity.
3. Confirm the identity has the right Foundry role assignment for the project.

The Microsoft documentation for Foundry authentication and authorization explains the supported identity flows and role assignments:

- https://learn.microsoft.com/en-us/azure/ai-foundry/concepts/authentication-authorization-foundry
- https://learn.microsoft.com/en-us/azure/ai-foundry/concepts/rbac-azure-ai-foundry

## Recommended least-privilege role

For a developer who only needs to work with a pre-deployed model, use the current **Foundry User** role.

Microsoft renamed the role formerly known as **Azure AI User**. In the current docs, the role to assign is **Foundry User**.

Use **Foundry Project Manager** only when the person must do broader project or deployment management, such as:

- creating or managing the Foundry project itself,
- creating or changing deployments,
- managing project-level resources or settings,
- assigning access for others.

For ordinary app development against an existing deployment, the narrower Foundry User role is the preferred least-privilege choice.

## Permission assignment checklist

If you are the project owner or have permission to manage access:

1. Open the Azure portal or the Foundry project access page.
2. Select the project scope first, then the deployment scope if needed by your organization’s setup.
3. Add the developer identity or group.
4. Assign **Foundry User** for code that only calls a pre-deployed model.
5. Use **Foundry Project Manager** only for administrators who need to manage the project or deployment lifecycle.
6. Save the role assignment and wait for propagation before testing locally.

## Local verification flow

After the role is assigned and the environment variables are set:

1. Sign in locally with Azure CLI.
2. Start the backend.
3. Run the app against the pre-deployed model.
4. Confirm the model call succeeds without embedding any credentials in code.

The repository’s automated tests should remain credential-free. A live Azure request is only a manual check when the environment is configured for it.

## What not to do

- Do not commit `.env` files.
- Do not commit keys, tokens, or connection strings.
- Do not describe an Azure live test as passed unless you actually ran it in your configured Azure environment.
- Do not grant broader roles than necessary for a pre-deployed model workflow.

## Related documentation

- `README.md` for the overall project and local setup.
- `docs/evaluation.md` for the offline evaluation harness and manual rubric.
- `docs/PROJECT_PLAN.md` for the roadmap and issue dependencies.
