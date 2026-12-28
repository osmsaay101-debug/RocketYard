#include "Activities/ClubGlass.h"
#include "Activities/ClubStage.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/RYUseKeys.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Controller.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"

AClubGlass::AClubGlass()
{
	bReplicates = true;
	SetReplicateMovement(true);
	SetNetUpdateFrequency(2.f);
	PrimaryActorTick.bCanEverTick = true; // until its look is known
	PrimaryActorTick.TickInterval = 0.05f;

	Bottom = CreateDefaultSubobject<USceneComponent>(TEXT("Bottom"));
	SetRootComponent(Bottom);
	Box = CreateDefaultSubobject<UBoxComponent>(TEXT("Box"));
	Box->SetupAttachment(Bottom);
	Box->SetRelativeLocation(FVector(0.0, 0.0, 11.0));
	Box->SetBoxExtent(FVector(9.0, 9.0, 11.0));
	Box->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Box->SetCollisionResponseToAllChannels(ECR_Ignore);
	Box->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	Box->SetCanEverAffectNavigation(false);
	auto Part = [this](const TCHAR* Name, USceneComponent* On)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		C->SetupAttachment(On);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCanEverAffectNavigation(false);
		C->SetCullDistance(3500.f);
		return C;
	};
	Glass = Part(TEXT("Glass"), Bottom);
	Liquid = Part(TEXT("Liquid"), Glass);
}

void AClubGlass::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AClubGlass, Stage);
	DOREPLIFETIME(AClubGlass, Kind);
	DOREPLIFETIME(AClubGlass, SipsLeft);
}

void AClubGlass::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	// A guest may get the glass before the stage, or before the stage knows its ship
	const FRYClubDrinkRow* Drink = IsValid(Stage) ? Stage->DrinkRow(Kind) : nullptr;
	if (Drink)
	{
		Glass->SetStaticMesh(Drink->Mesh);
		Liquid->SetStaticMesh(Drink->Liquid);
		Liquid->SetRelativeLocation(FVector(0.0, 0.0, Drink->LiquidBottom));
		Liquid->SetRelativeScale3D(FVector(1.0, 1.0, FMath::Clamp(static_cast<double>(SipsLeft) / FMath::Max(1, Drink->Sips), 0.03, 1.0)));
		SetActorTickEnabled(false);
	}
}

void AClubGlass::Interact_Implementation(AController* Interactor)
{
	// Who, how far, how often: AClubStage::ServerTake
	ACH_Prisoner* Prisoner = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	if (HasAuthority() && Prisoner && IsValid(Stage))
	{
		Stage->ServerTake(Prisoner, this); // can destroy this
	}
}

FText AClubGlass::GetInteractPrompt_Implementation() const
{
	const FRYClubDrinkRow* Drink = IsValid(Stage) ? Stage->DrinkRow(Kind) : nullptr;
	return Drink ? RYUseKeys::Line(ERYUse::Take, FString::Printf(TEXT("Al: %s (%d/%d)"), *Drink->DisplayName.ToString(), SipsLeft, Drink->Sips)) : FText::GetEmpty();
}
