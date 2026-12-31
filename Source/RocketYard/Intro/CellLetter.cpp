#include "Intro/CellLetter.h"

#include "Activities/SolitaryCell.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PS_Prisoner.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Misc/App.h"
#include "Net/UnrealNetwork.h"
#include "Tactile/RYTactileFX.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UObject/ConstructorHelpers.h"

static TAutoConsoleVariable<int32> CVarLockSkill(
	TEXT("ry.LockSkill"),
	-1,
	TEXT("The cell lock can only be picked after the letter on the bed was read. -1 = yes, but not when the game runs unattended (tests); 0 = no; 1 = always. Read by the server."),
	ECVF_Default);

namespace
{
	constexpr float ReadRange = 330.f;
	/** The mattress as seen from the jamb the door hangs on: the cells on one side are the others turned round, their beds are not */
	constexpr double BedX = -291.0, BedZ = 69.5, BedYMirrored = 118.0, BedY = -254.0;
	/** The wall with the plans in the hidden workshop (SM_Shop_MapWall, place_workshop_g267.py), and the empty sea of its big map */
	const FTransform PlanWall(FRotator(0.f, -22.f, 0.f), FVector(-2395.0, 7690.0, 120.0));
	const FVector OnPlanWall(4.0, 17.0, 180.0);
	/** G-350: the journal on the big bench (SM_Shop_Bench), before the small tin rocket; its pages are read from where one stands at the bench */
	const FTransform OnBench(FRotator(0.f, -7.f, 0.f), FVector(-1218.0, 7242.0, 212.2));
}

bool ACellLetter::LockWantsSkill()
{
	const int32 Mode = CVarLockSkill.GetValueOnGameThread();
	return Mode >= 0 ? Mode == 1 : !FApp::IsUnattended();
}

FString ACellLetter::TextOf(ERYLetter Kind)
{
	return Kind == ERYLetter::Cell
		? TEXT("bu yatak benimdi, artık senin.\n\nburada gardiyanlar insanlara hiç iyi davranmaz (tatlı olsan bile). günlük kotayı doldurun yoksa gece hücrede kalırsınız. dolarsa geceleri avluya çıkabiliyosunuz.\n\nbi de şunu bil: madenin ilk salonunda düşmüş taşlar var. arkasında gizli bi oda yaptık.\n\ngünlüğümü oradaki tezgaha bıraktım. buradan nasıl çıkılır hepsi onda yazıyo.\n\nkimseye söyleme :)")
		: TEXT("gece gemiler geliyo.\n\nağır balıklar hazine yutmuş olabilir.\ntarlada şifalı otlar var.\nmadende elmaslar var.\n\nbunları xrayden gizlice geçirin, gece orada satın ve roketi yapın.");
}

void ACellLetter::SpawnAll(UWorld* World, const TArray<TObjectPtr<ASolitaryCell>>& Cells)
{
	const auto Lay = [World](ERYLetter Kind, const FTransform& At)
	{
		if (ACellLetter* Letter = World->SpawnActorDeferred<ACellLetter>(StaticClass(), At, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn))
		{
			Letter->Kind = Kind;
			Letter->FinishSpawning(At);
		}
	};
	for (const ASolitaryCell* Cell : Cells)
	{
		if (Cell)
		{
			// The page's head away from the door, as one who comes in reads it; laid down, not measured
			const FVector On(BedX, Cell->GetNumber() <= 4 ? BedYMirrored : BedY, BedZ);
			Lay(ERYLetter::Cell, FTransform(FRotator(0.f, 180.f + (Cell->GetNumber() * 7) % 23 - 11.f, 0.f), On) * Cell->GetActorTransform());
		}
	}
	if (Cells.Num() > 0)
	{
		Lay(ERYLetter::Workshop, FTransform(FRotator(0.f, 0.f, 3.f), OnPlanWall) * PlanWall);
		Lay(ERYLetter::Journal, OnBench);
	}
}

ACellLetter::ACellLetter()
{
	bReplicates = true;
	SetNetUpdateFrequency(2.f);
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickInterval = 0.25f;

	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Sheet = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Sheet"));
	Sheet->SetupAttachment(RootComponent);
	Pick = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Pick"));
	Pick->SetupAttachment(RootComponent);
	Pick->SetRelativeLocationAndRotation(FVector(8.0, 15.0, 0.6), FRotator(0.f, 24.f, 0.f));
	for (UStaticMeshComponent* Part : { Sheet.Get(), Pick.Get() })
	{
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->SetCanEverAffectNavigation(false);
		Part->SetCullDistance(2500.f);
	}
	static ConstructorHelpers::FObjectFinder<UStaticMesh> PickFinder(TEXT("/Game/Art/Tactile/SM_Lock_Pick.SM_Lock_Pick"));
	Pick->SetStaticMesh(PickFinder.Object);

	InteractBox = CreateDefaultSubobject<UBoxComponent>(TEXT("InteractBox"));
	InteractBox->SetupAttachment(RootComponent);
	InteractBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	InteractBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	InteractBox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	InteractBox->SetCanEverAffectNavigation(false);
}

void ACellLetter::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME_CONDITION(ACellLetter, Kind, COND_InitialOnly);
}

void ACellLetter::BeginPlay()
{
	Super::BeginPlay();
	const bool bCell = Kind == ERYLetter::Cell;
	Sheet->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, bCell ? TEXT("/Game/Art/Props/Letter/SM_CellLetter.SM_CellLetter")
		: Kind == ERYLetter::Journal ? TEXT("/Game/Art/Props/Letter/SM_RocketJournal.SM_RocketJournal") : TEXT("/Game/Art/Props/Letter/SM_WorkshopNote.SM_WorkshopNote")));
	Pick->SetVisibility(bCell);
	// Larger than the paper: it is small and lies low
	InteractBox->SetBoxExtent(bCell ? FVector(16.0, 18.0, 5.0) : Kind == ERYLetter::Journal ? FVector(13.0, 18.0, 6.0) : FVector(3.0, 15.0, 18.0));
	SetActorTickEnabled(bCell && GetNetMode() != NM_DedicatedServer);
}

void ACellLetter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const APlayerController* Local = GetWorld()->GetFirstPlayerController();
	const APS_Prisoner* Mine = Local ? Local->GetPlayerState<APS_Prisoner>() : nullptr;
	Pick->SetVisibility(!Mine || !Mine->bKnowsLocks);
}

void ACellLetter::Interact_Implementation(AController* Interactor)
{
	// Who: any player. From how far: the server's own measure. How often: reading again changes nothing
	APC_PrisonerController_K2* Player = Cast<APC_PrisonerController_K2>(Interactor);
	const APawn* Reader = Player ? Player->GetPawn() : nullptr;
	if (!HasAuthority() || !Reader || FVector::Dist(Reader->GetActorLocation(), GetActorLocation()) > ReadRange)
	{
		return;
	}
	bool bLearnt = false;
	APS_Prisoner* Mine = Player->GetPlayerState<APS_Prisoner>();
	if (Kind == ERYLetter::Cell && Mine && !Mine->bKnowsLocks)
	{
		Mine->bKnowsLocks = bLearnt = true;
		Mine->ForceNetUpdate();
	}
	Player->Client_OpenLetter(Kind, bLearnt);
}

FText ACellLetter::GetInteractPrompt_Implementation() const
{
	return Kind == ERYLetter::Cell ? INVTEXT("[E] Mektubu Oku") : Kind == ERYLetter::Journal ? INVTEXT("[E] Günlüğü Oku") : INVTEXT("[E] Notu Oku");
}

bool ACellLetter::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const
{
	OutPlace = GetActorLocation() + (Kind != ERYLetter::Workshop ? FVector(0.0, 0.0, 6.0) : GetActorForwardVector() * 2.0);
	return true;
}
