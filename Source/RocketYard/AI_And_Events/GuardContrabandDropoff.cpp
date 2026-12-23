#include "AI_And_Events/GuardContrabandDropoff.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/PC_PrisonerController.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"

AGuardContrabandDropoff::AGuardContrabandDropoff()
{
	bReplicates = true;

	BoxMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BoxMesh"));
	BoxMesh->SetCollisionProfileName(TEXT("BlockAll"));
	RootComponent = BoxMesh;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> MeshFinder(TEXT("/Game/Art/Security/SM_GuardDropoffBox.SM_GuardDropoffBox"));
	if (MeshFinder.Succeeded()) { BoxMesh->SetStaticMesh(MeshFinder.Object); }

	static ConstructorHelpers::FObjectFinder<USoundBase> SfxFinder(TEXT("/Game/Audio/Environment/SFX_Fish_Catch.SFX_Fish_Catch"));
	if (SfxFinder.Succeeded()) { DropoffSound = SfxFinder.Object; }
}

void AGuardContrabandDropoff::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || !Interactor)
	{
		return;
	}

	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Interactor->GetPawn());
	UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	if (!Stash)
	{
		return;
	}

	if (Stash->SecretStash.Num() == 0)
	{
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Teslim edilecek kacak esyan yok.")), ENotifySeverity::Warning);
		}
		return;
	}

	// Surrender 1 contraband item from SecretStash -> -20% Suspicion + Quota credit
	FInventoryItemData Item = Stash->SecretStash[0];
	if (Item.Quantity > 1)
	{
		Stash->SecretStash[0].Quantity -= 1;
	}
	else
	{
		Stash->SecretStash.RemoveAt(0);
	}

	Stash->ReduceSuspicion(20.f);
	if (AGM_PrisonIsland* GM = GetWorld() ? GetWorld()->GetAuthGameMode<AGM_PrisonIsland>() : nullptr)
	{
		GM->AddResourceToQuota(Item.ItemId, FMath::Max(1, Item.QuotaValue));
	}

	if (DropoffSound && GetWorld())
	{
		UGameplayStatics::PlaySoundAtLocation(this, DropoffSound, GetActorLocation(), 0.9f, 1.15f);
	}

	if (PC)
	{
		const FString Label = Item.DisplayName.IsEmpty() ? Item.ItemId.ToString() : Item.DisplayName.ToString();
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
			TEXT("Gardiyan kutusuna teslim edildi: %s (-20%% Suphe, +Kota)"), *Label)), ENotifySeverity::Success);
	}
}

FText AGuardContrabandDropoff::GetInteractPrompt_Implementation() const
{
	return FText::FromString(TEXT("[E] Kacak Esyayi Gardiyana Teslim Et (-Suphe)"));
}
