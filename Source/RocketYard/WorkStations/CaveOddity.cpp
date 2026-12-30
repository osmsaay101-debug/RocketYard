#include "WorkStations/CaveOddity.h"
#include "WorkStations/SeaCatch.h"

#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/RYGuardDirectorSubsystem.h"
#include "AI_And_Events/WatchRules.h"
#include "Animation/RYCharacterAnimInstance.h"
#include "Animation/RYRagdoll.h"
#include "Camera/CameraComponent.h"
#include "Chaos/TriangleMeshImplicitObject.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SphereComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Engine/AssetManager.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Environment/SeaWaterVolume.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "PhysicsEngine/BodySetup.h"
#include "Player/CH_Prisoner.h"
#include "Player/RYFirstPersonHands.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerInteraction.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/COMP_PrisonerWatch.h"
#include "Player/COMP_ProximityVoice.h"
#include "Player/COMP_SeaJunk.h"
#include "ProceduralMeshComponent.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundWaveProcedural.h"
#include "Tactile/RYTactileComponent.h"
#include "UObject/ConstructorHelpers.h"
#include "UObject/Package.h"
#include "WorkStations/BrakeCart.h"
#include "WorkStations/DailyCave.h"
#include "WorkStations/FishScale.h"
#include "WorkStations/OddityLocal.h"
#include "WorkStations/Tuktuk.h"

namespace OddLocal
{
	/** Every find of every world in this process: a handful of absurd ones and the stone that lies about */
	TArray<TWeakObjectPtr<ACaveOddity>> All;

	/** The camera of a prisoner on the toilet, from the seat point (the sitting clip of G-47 puts the head there) */
	const FVector SeatEye(60.0, 0.0, 116.0);
	/** How long before a stale floor counts as gone, and how far below the last good place a fall is a fall out of the world */
	constexpr double FloorEvery = 1.0;
	constexpr double LostDepth = 4000.0;
	constexpr double Shallow = 60.0;      // G-236: knee-deep water (cm): what lies there can be picked up
	constexpr float SinkSeconds = 2.f;    // ... what has fallen into deeper water goes under and is gone after this
	constexpr float SinkDamping = 3.f;    // ... slowed down by the water
	/** G-75: rows of DT_CaveOddities; the stones their Size stands for; from this distance on (cm) a lying piece is not drawn */
	const FName StoneRow(TEXT("LootStone")), FindRow(TEXT("LootFind"));
	constexpr float FullPiece = 4.f;
	constexpr float LootDrawDistance = 4500.f;
	constexpr float GoodsDrawDistance = 9000.f; // G-89: out on the island
	/** G-156: one crack in this time (s); what is slower than this (cm/s) does not fly; how far his arms reach for it from the chest (cm);
	 *  how long his own throw is out of his reach (s) */
	constexpr double CrackEvery = 0.6;
	constexpr double FlyingSpeed = 220.0;
	constexpr double CatchReach = 260.0;
	constexpr double OwnThrowWait = 0.5;
	constexpr int32 NumLights = 6;
	const FLinearColor LightColors[NumLights] = {
		FLinearColor(1.f, 0.08f, 0.12f), FLinearColor(0.1f, 0.45f, 1.f), FLinearColor(0.15f, 1.f, 0.2f),
		FLinearColor(1.f, 0.15f, 0.9f), FLinearColor(1.f, 0.75f, 0.08f), FLinearColor(0.1f, 1.f, 0.95f) };

	void Tell(const APawn* Who, const FString& Text, ENotifySeverity Severity)
	{
		if (APC_PrisonerController* PC = Who ? Cast<APC_PrisonerController>(Who->GetController()) : nullptr)
		{
			PC->Client_ShowStatusMessage(FText::FromString(Text), Severity);
		}
	}

	/** Both hands are his own and he is on his feet */
	bool HandsFree(const ACH_Prisoner* Who)
	{
		const URYTactileComponent* Tactile = Who ? Who->GetTactileComponent() : nullptr;
		return IsValid(Who) && !Who->IsTased() && !Who->IsGettingUp() && !Who->IsSeated() && !Who->IsAdminSpectating() && !Who->GetCarriedActor()
			&& !Who->GetHeldFloppingFish() && !(Tactile && Tactile->GetActiveStation());
	}

	/** Can go on holding what he has in his hands */
	bool CanHold(const ACH_Prisoner* Who)
	{
		return !Who->IsTased() && !Who->IsGettingUp() && !Who->IsSeated() && !Who->IsAdminSpectating() && !Who->GetHeldFloppingFish();
	}

	FRotator Aim(const ACH_Prisoner* Who)
	{
		return Who->GetController() ? Who->GetControlRotation() : Who->GetBaseAimRotation();
	}

	/** G-156: a cracked ore shines less */
	FLinearColor Worn(const FLinearColor& Color, int32 Wear)
	{
		const float Left = 1.f - 0.15f * Wear;
		return FLinearColor(Color.R * Left, Color.G * Left, Color.B * Left, Color.A);
	}

	// Sounds no asset exists for, made once
	enum class EMade : uint8 { Drum, Squeal, Flush, Boom, Num };
	constexpr int32 Rate = 22050;

	const TArray<int16>& Made(EMade Which)
	{
		static TArray<int16> Cache[static_cast<int32>(EMade::Num)];
		TArray<int16>& Out = Cache[static_cast<int32>(Which)];
		if (Out.Num() > 0)
		{
			return Out;
		}
		const float Seconds = Which == EMade::Drum ? 0.22f : (Which == EMade::Squeal ? 1.1f : (Which == EMade::Boom ? 1.6f : 3.2f));
		Out.SetNumUninitialized(FMath::RoundToInt(Seconds * Rate));
		FRandomStream Rand(52);
		float Phase = 0.f, Low = 0.f, Low2 = 0.f;
		for (int32 i = 0; i < Out.Num(); ++i)
		{
			const float T = static_cast<float>(i) / Rate;
			const float Noise = Rand.FRandRange(-1.f, 1.f);
			float S = 0.f;
			switch (Which)
			{
			case EMade::Drum: // the skin and the rattling wires under it
				Phase += 2.f * PI * (165.f + 130.f * FMath::Exp(-T * 45.f)) / Rate;
				S = FMath::Sin(Phase) * FMath::Exp(-T * 24.f) * 0.75f + Noise * FMath::Exp(-T * 32.f) * 0.5f;
				break;
			case EMade::Squeal: // a microphone that hears itself: climbs, screams, is cut off
				Phase += 2.f * PI * (1500.f + 1100.f * FMath::Min(1.f, T / 0.4f) + 45.f * FMath::Sin(T * 2.f * PI * 6.f)) / Rate;
				S = FMath::Clamp(FMath::Sin(Phase) * 1.6f + FMath::Sin(Phase * 0.5f) * 0.3f, -1.f, 1.f) * FMath::Square(FMath::Min(1.f, T / 0.3f)) * FMath::Min(1.f, (Seconds - T) / 0.05f) * 0.5f;
				break;
			case EMade::Boom: // G-165: a blow in the belly, and the rubble after it
				Low += (Noise - Low) * (0.03f + 0.5f * FMath::Exp(-T * 14.f));
				Phase += 2.f * PI * (34.f + 75.f * FMath::Exp(-T * 9.f)) / Rate;
				S = FMath::Clamp(FMath::Sin(Phase) * FMath::Exp(-T * 3.6f) * 1.5f + Low * 2.6f * FMath::Exp(-T * 3.f), -1.f, 1.f) * FMath::Min(1.f, (Seconds - T) / 0.2f);
				break;
			default: // water rushing down, then the pipe swallows the rest
				Low += (Noise - Low) * 0.22f;
				Low2 += (Low - Low2) * 0.35f;
				Phase += 2.f * PI * (85.f + 45.f * FMath::Sin(T * 2.f * PI * 5.f)) / Rate;
				S = Low2 * 2.4f * FMath::Min(1.f, T / 0.15f) * FMath::Square(FMath::Clamp((Seconds - T) / 2.2f, 0.f, 1.f))
					+ FMath::Sin(Phase) * 0.4f * FMath::Clamp((T - 1.6f) / 0.5f, 0.f, 1.f) * FMath::Clamp((Seconds - T) / 0.5f, 0.f, 1.f) * (0.5f + 0.5f * FMath::Sin(T * 2.f * PI * 9.f));
				break;
			}
			Out[i] = static_cast<int16>(FMath::Clamp(S, -1.f, 1.f) * 26000.f);
		}
		return Out;
	}

	void PlayMade(const UObject* Context, EMade Which, const FVector& At, float Volume, float Pitch, USoundAttenuation* Attenuation)
	{
		// Procedural waves ignore the play pitch: resampled, as URYTactileFX::Sound does it
		const TArray<int16>& From = Made(Which);
		const float P = FMath::Clamp(Pitch, 0.5f, 2.f);
		TArray<int16> Play;
		Play.SetNumUninitialized(FMath::Max(1, FMath::FloorToInt(From.Num() / P)));
		for (int32 i = 0; i < Play.Num(); ++i)
		{
			Play[i] = From[FMath::Min(From.Num() - 1, FMath::FloorToInt(i * P))];
		}
		USoundWaveProcedural* Wave = NewObject<USoundWaveProcedural>(GetTransientPackage());
		Wave->SetSampleRate(Rate);
		Wave->NumChannels = 1;
		Wave->Duration = static_cast<float>(Play.Num()) / Rate;
		Wave->SoundGroup = SOUNDGROUP_Default;
		Wave->bLooping = false;
		Wave->QueueAudio(reinterpret_cast<const uint8*>(Play.GetData()), Play.Num() * sizeof(int16));
		UGameplayStatics::PlaySoundAtLocation(Context, Wave, At, Volume, 1.f, 0.f, Attenuation);
	}

	/** Something that can move and carry a find along: the elevator's cage, the cart's hopper */
	bool CarriesThings(const UPrimitiveComponent* Floor)
	{
		if (const ADailyCave* Cave = Floor ? Cast<ADailyCave>(Floor->GetOwner()) : nullptr)
		{
			return Floor == Cave->GetCage(); // the rest of the mine stands still, and the mine itself moves what lies there on a new day
		}
		return Floor && Floor->Mobility == EComponentMobility::Movable && !Floor->IsSimulatingPhysics() && Floor->IsSupportedForNetworking() && Floor->GetOwner()
			&& Floor->GetOwner()->GetIsReplicated() && !Floor->GetOwner()->IsA<APawn>() && !Floor->GetOwner()->IsA<ACaveOddity>();
	}
}

// =====================================================================================================================
// Setup
// =====================================================================================================================

ACaveOddityBall::ACaveOddityBall(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer.SetDefaultSubobjectClass<USphereComponent>(TEXT("Body")))
{
}

ACaveOddity::ACaveOddity(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostPhysics; // after the bodies have moved, so a held find does not lag behind the hands
	bReplicates = true;
	bAlwaysRelevant = true; // a handful of them, and a carried one matters far away (the megaphone)
	SetReplicatingMovement(true);
	SetNetUpdateFrequency(30.f);
	SetMinNetUpdateFrequency(2.f);

	Body = CreateDefaultSubobject<UShapeComponent, UBoxComponent>(TEXT("Body"));
	SetRootComponent(Body);
	Body->SetMobility(EComponentMobility::Movable);
	Body->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	Body->SetCollisionObjectType(ECC_PhysicsBody);
	Body->SetCollisionResponseToAllChannels(ECR_Block);
	Body->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
	Body->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	Body->SetGenerateOverlapEvents(false);
	Body->SetCanEverAffectNavigation(false);
	Body->CanCharacterStepUpOn = ECB_No;
	Body->BodyInstance.bUseCCD = true;
	Body->SetNotifyRigidBodyCollision(true);

	SeatPoint = CreateDefaultSubobject<USceneComponent>(TEXT("SeatPoint"));
	SeatPoint->SetupAttachment(Body);

	Visual = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Visual"));
	Visual->SetupAttachment(Body);
	Visual->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Visual->SetCanEverAffectNavigation(false);

	Arms = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Arms"));
	Arms->SetupAttachment(Body);
	Arms->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Arms->SetCanEverAffectNavigation(false);
	Arms->SetCastShadow(false);
	Arms->SetVisibility(false);

	static ConstructorHelpers::FObjectFinder<UDataTable> TableFinder(TEXT("/Game/Data/DT_CaveOddities.DT_CaveOddities"));
	Table = TableFinder.Object;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> ArmsFinder(TEXT("/Game/Art/Characters/Rigged/SM_Prisoner_V3_FPArms_Ball.SM_Prisoner_V3_FPArms_Ball"));
	Arms->SetStaticMesh(ArmsFinder.Object);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CobFinder(TEXT("/Game/Art/Props/Goods/SM_Goods_Corn.SM_Goods_Corn"));
	CobMesh = CobFinder.Object;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> RopeFinder(TEXT("/Game/Art/Fishing/SM_Fish_BackRope.SM_Fish_BackRope"));
	BackRopeMesh = RopeFinder.Object;
	static ConstructorHelpers::FObjectFinder<USoundBase> HornFinder(TEXT("/Game/Audio/Radio/SFX_Prop_RustyAirhorn.SFX_Prop_RustyAirhorn"));
	HornSound = HornFinder.Object;
	static ConstructorHelpers::FObjectFinder<USoundBase> DrumFinder(TEXT("/Game/Audio/Radio/SFX_Prop_SnareDrum.SFX_Prop_SnareDrum"));
	DrumSound = DrumFinder.Object;
	static ConstructorHelpers::FObjectFinder<USoundBase> PlopFinder(TEXT("/Game/Audio/Dorm/SFX_Dorm_ToiletPlop_01.SFX_Dorm_ToiletPlop_01"));
	PlopSound = PlopFinder.Object;
	static ConstructorHelpers::FObjectFinder<USoundAttenuation> LoudFinder(TEXT("/Game/Audio/Environment/ATT_LoudEvents.ATT_LoudEvents"));
	LoudSound = LoudFinder.Object;
}

void ACaveOddity::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ACaveOddity, RowName);
	DOREPLIFETIME(ACaveOddity, LootStone);
	DOREPLIFETIME(ACaveOddity, LootLuck);
	DOREPLIFETIME(ACaveOddity, Goods);
	DOREPLIFETIME(ACaveOddity, Inside);
	DOREPLIFETIME(ACaveOddity, BasketLevel);
	DOREPLIFETIME(ACaveOddity, Wear);
	DOREPLIFETIME(ACaveOddity, Helper);
	DOREPLIFETIME(ACaveOddity, Sitter);
	DOREPLIFETIME(ACaveOddity, bOnBack);
	DOREPLIFETIME(ACaveOddity, bLit);
	DOREPLIFETIME(ACaveOddity, BangAt);
}

ACaveOddity* ACaveOddity::Make(UWorld* World, FName Row, uint8 Stone, uint8 Luck, const FVector& Where, const FVector& Toss)
{
	if (!World || World->GetNetMode() == NM_Client)
	{
		return nullptr;
	}
	const UDataTable* Rows = GetDefault<ACaveOddity>()->Table;
	const FCaveOddityRow* Found = Rows ? Rows->FindRow<FCaveOddityRow>(Row, TEXT("CaveOddity"), false) : nullptr;
	if (!Found)
	{
		UE_LOG(LogTemp, Warning, TEXT("CaveOddity: no row %s in DT_CaveOddities"), *Row.ToString());
		return nullptr;
	}
	const FTransform At(FRotator(0.f, FMath::FRandRange(-180.f, 180.f), 0.f), Where);
	ACaveOddity* Find = World->SpawnActorDeferred<ACaveOddity>(Found->bBall ? ACaveOddityBall::StaticClass() : ACaveOddity::StaticClass(), At, nullptr, nullptr,
		ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (!Find)
	{
		return nullptr;
	}
	Find->RowName = Row;
	Find->LootStone = Stone;
	Find->LootLuck = Luck;
	Find->FinishSpawning(At);
	if (!IsValid(Find))
	{
		return nullptr;
	}
	Find->Loosen(Toss);
	Find->PoppedAt = World->GetTimeSeconds();
	if (Find->Info.Kind == ECaveOddity::SeaMine)
	{
		Find->BangAt = static_cast<float>(Find->ServerNow() + 6.6); // G-165: it lands after 0.6 s
		Find->bLit = true;
	}
	else if (Find->Info.Kind == ECaveOddity::Dentures)
	{
		Find->QuietAt = Find->PoppedAt + 60.0;
	}
	if (!Find->Info.bUpright)
	{
		Find->Body->SetPhysicsAngularVelocityInDegrees(FMath::VRand() * 160.f);
	}
	return Find;
}

ACaveOddity* ACaveOddity::PopLoot(UWorld* World, int32 Stone, uint8 Luck, const FVector& Where, const FVector& Toss, const FVector& SafeSpot)
{
	const bool bStone = Stone > 0;
	if (!bStone && Luck == NoLuck)
	{
		return nullptr;
	}
	ACaveOddity* Piece = Make(World, bStone ? OddLocal::StoneRow : OddLocal::FindRow, static_cast<uint8>(FMath::Clamp(Stone, 0, 250)), bStone ? NoLuck : Luck, Where, Toss);
	if (Piece)
	{
		Piece->SafeSpot = SafeSpot;
	}
	return Piece;
}

void ACaveOddity::IgnoreLoot(const UWorld* World, FCollisionQueryParams& Params)
{
	for (const TWeakObjectPtr<ACaveOddity>& Weak : OddLocal::All)
	{
		if (const ACaveOddity* O = Weak.Get(); O && (O->IsLoot() || O->IsGoodsPiece() || O->IsTool()) && O->GetWorld() == World)
		{
			Params.AddIgnoredActor(O);
		}
	}
}

FString ACaveOddity::Upper(const FString& Text)
{
	static const FString Small(TEXT("çğıöşüiâîû")), Big(TEXT("ÇĞIÖŞÜİÂÎÛ"));
	FString Out = Text;
	for (TCHAR& Letter : Out)
	{
		int32 At = INDEX_NONE;
		Letter = Small.FindChar(Letter, At) ? Big[At] : FChar::ToUpper(Letter);
	}
	return Out;
}

int32 ACaveOddity::GetValue() const
{
	FInventoryItemData Item;
	const ADailyCave* Cave = LootLuck != NoLuck ? ADailyCave::Get(GetWorld()) : nullptr;
	return WornValue(Cave && Cave->MakeFind(LootLuck, Item) ? Item.BaseValue : Info.Value, Wear);
}

FString ACaveOddity::GetFindName() const
{
	if (LootStone > 0)
	{
		return FString::Printf(TEXT("%s x%d"), *Info.DisplayName, LootStone);
	}
	if (IsBasket())
	{
		return FString::Printf(TEXT("%s (%d/%d)"), *Info.DisplayName, GetInside(), GetBasketMost());
	}
	if (IsGoodsPiece())
	{
		const FString Name = Goods.DisplayName.IsEmpty() ? Goods.ItemId.ToString() : Goods.DisplayName.ToString();
		return Goods.Quantity > 1 ? FString::Printf(TEXT("%s x%d"), *Name, Goods.Quantity)
			: Goods.bWeighed && Goods.WeightKg > 0.f ? FString::Printf(TEXT("%s (%s)"), *Name, *FRYSeaCatch::KgText(Goods.WeightKg)) : Name;
	}
	FInventoryItemData Item;
	const ADailyCave* Cave = LootLuck != NoLuck ? ADailyCave::Get(GetWorld()) : nullptr;
	return (Cave && Cave->MakeFind(LootLuck, Item) ? Item.DisplayName.ToString() : Info.DisplayName) + WearWords(Wear);
}

void ACaveOddity::AllRows(const UObject* Context, TArray<FName>& OutRows)
{
	OutRows.Reset();
	if (const UDataTable* Rows = GetDefault<ACaveOddity>()->Table)
	{
		Rows->ForeachRow<FCaveOddityRow>(TEXT("CaveOddity"), [&OutRows](const FName& Key, const FCaveOddityRow& Row)
		{
			if (Row.Kind != ECaveOddity::GoldToilet && Row.Kind != ECaveOddity::Loot && !IsJunk(Row.Kind) && !IsShop(Row.Kind))
			{
				OutRows.Add(Key);
			}
		});
	}
}

void ACaveOddity::BeginPlay()
{
	Super::BeginPlay();
	OddLocal::All.AddUnique(this);
	ApplyRow();
	if (NetTime < 0.0) // the server's first position can arrive before this
	{
		NetLocation = GetActorLocation();
		NetRotation = GetActorQuat();
	}
	if (HasAuthority())
	{
		SafeSpot = GetActorLocation();
		Body->OnComponentHit.AddDynamic(this, &ACaveOddity::OnBodyHit);
	}
}

void ACaveOddity::EndPlay(const EEndPlayReason::Type Reason)
{
	if (HasAuthority() && Reason == EEndPlayReason::Destroyed)
	{
		LeaveBed();
		// Sold or taken away with somebody's hands or body still on it
		if (IsValid(Sitter) && Sitter->GetSeat() == SeatPoint)
		{
			StandUp(Sitter);
		}
		Helper = nullptr;
		ACH_Prisoner* Holder = GetHolder();
		if (IsValid(Holder) && Holder->GetCarriedActor() == this)
		{
			Holder->GetCarryComponent()->Server_DropCarriedActor();
		}
	}
	NoteHolder(nullptr); // his voice and his steps are his own again
	Sitter = nullptr;
	UpdateSeatEye(0.f);
	OddLocal::All.RemoveAll([this](const TWeakObjectPtr<ACaveOddity>& O) { return !O.IsValid() || O.Get() == this; });
	Super::EndPlay(Reason);
}

void ACaveOddity::OnRep_Row()
{
	ApplyRow();
	ShowBasketLevel();
	ShowInside();
}

void ACaveOddity::OnRep_Wake() { Wake(); }

void ACaveOddity::OnRep_Wear() { ShowWear(); }

float ACaveOddity::SizeOfStone(int32 Stone) { return FMath::Clamp(FMath::Pow(Stone / OddLocal::FullPiece, 1.f / 3.f), 0.55f, 1.5f); }

void ACaveOddity::ApplyRow()
{
	if (RowName.IsNone() || (AppliedRow == RowName && AppliedStone == LootStone && AppliedFish == Goods.ItemId && AppliedKg == Goods.WeightKg))
	{
		return;
	}
	const FCaveOddityRow* Row = Table ? Table->FindRow<FCaveOddityRow>(RowName, TEXT("CaveOddity"), false) : nullptr;
	if (!Row)
	{
		return;
	}
	AppliedRow = RowName;
	AppliedStone = LootStone;
	AppliedFish = Goods.ItemId;
	AppliedKg = Goods.WeightKg;
	Info = *Row;
	if (LootStone > 0)
	{
		// More stones are a bigger and heavier piece
		const float Part = LootStone / OddLocal::FullPiece;
		Info.Size *= SizeOfStone(LootStone);
		Info.MassKg *= FMath::Clamp(Part, 0.25f, 3.f);
		Info.Pace = FMath::Lerp(1.f, Info.Pace, FMath::Clamp(Part, 0.25f, 1.5f));
		Info.ThrowSpeed /= FMath::Sqrt(FMath::Clamp(Part, 0.6f, 3.f)); // G-156
	}
	else if (UStaticMesh* Ore = LootLuck != NoLuck ? ADailyCave::GetFindMesh(LootLuck) : nullptr)
	{
		Info.Mesh = Ore; // G-76: every ore has a model of its own (DT_CaveLuck)
	}
	else if (const FSeaCatchRow* Fish = Info.BasketFor.IsNone() ? FRYSeaCatch::Of(Goods) : nullptr)
	{
		// G-163: a heavy fish is a big one, and one that was opened stays open
		Info.Size *= FRYSeaCatch::SizeOf(Goods);
		Info.MassKg = FMath::Clamp(Goods.WeightKg > 0.f ? Goods.WeightKg : Info.MassKg, 0.3f, 60.f);
		UStaticMesh* Looks = Goods.ItemId == FRYSeaCatch::SpoiledId && Fish->OpenMesh ? Fish->OpenMesh : Fish->Mesh;
		if (Looks)
		{
			Info.Mesh = Looks;
		}
	}
	Info.Size = Info.Size.ComponentMax(FVector(4.0));

	if (UBoxComponent* Box = Cast<UBoxComponent>(Body))
	{
		Box->SetBoxExtent(HalfSize());
	}
	else if (USphereComponent* Ball = Cast<USphereComponent>(Body))
	{
		Ball->SetSphereRadius(static_cast<float>(HalfSize().Z));
	}
	Body->SetCollisionResponseToChannel(ECC_Pawn, Info.bBlocksPeople ? ECR_Block : ECR_Ignore);
	Body->SetMassOverrideInKg(NAME_None, FMath::Max(0.2f, Info.MassKg));
	Body->SetLinearDamping(Info.LinearDamping);
	Body->SetAngularDamping(Info.AngularDamping);
	SeatPoint->SetRelativeLocation(Info.SeatOffset - FVector(0.0, 0.0, HalfSize().Z));
	Arms->SetRelativeScale3D(FVector(FMath::Max(0.01f, Info.ArmsScale)));

	if (UStaticMesh* Ready = Info.Mesh.Get())
	{
		ShowMesh(Ready);
	}
	else if (URYTactileFX::ShowsCosmetics(this))
	{
		const TSoftObjectPtr<UStaticMesh> Wanted = Info.Mesh;
		if (Wanted.IsNull())
		{
			ShowMesh(nullptr);
		}
		else
		{
			UAssetManager::GetStreamableManager().RequestAsyncLoad(Wanted.ToSoftObjectPath(),
				FStreamableDelegate::CreateWeakLambda(this, [this, Wanted]() { ShowMesh(Wanted.Get()); }));
		}
	}
	Wake();
}

void ACaveOddity::ShowMesh(UStaticMesh* Mesh)
{
	if (Mesh)
	{
		const FBox Box = MeshBox(Mesh);
		const FVector Mid = Box.GetCenter();
		if (IsLoot() || Info.Kind == ECaveOddity::Loot)
		{
			// The rock and the nugget were made for other places: brought to the size of the body
			// G-89: a bar drawn from corner to corner of its box (the metal support) is laid flat round its middle
			const bool bSlanted = Info.MeshTurn.Pitch != 0.0;
			const double Long = bSlanted ? FVector2D(Box.GetSize().X, Box.GetSize().Z).Size() : Box.GetSize().GetMax();
			const double Fit = IsTool() ? 1.0 : Info.Size.GetMax() / FMath::Max(1.0, Long); // G-103: a tool is as big as in the hand
			const FBox Lies = Box.TransformBy(FTransform(Info.MeshTurn));
			// G-102: the bar goes through its origin. The middle of the turned box lies 4 cm beside it: the support hung in the air
			const FVector Along = Info.Size.X >= Info.Size.Y ? FVector(Lies.GetCenter().X, 0.0, 0.0) : FVector(0.0, Lies.GetCenter().Y, 0.0);
			const bool bDiagonal = !FMath::IsNearlyZero(FMath::Fmod(Info.MeshTurn.Pitch, 90.0)); // what only stands on its end (the net of G-103) is centred as before
			VisualRest = FTransform(Info.MeshTurn, bSlanted ? (bDiagonal ? -Along : -Lies.GetCenter()) * Fit
				: FVector(-Lies.GetCenter().X, -Lies.GetCenter().Y, -Lies.Min.Z) * Fit - FVector(0.0, 0.0, HalfSize().Z), FVector(Fit));
		}
		else
		{
			VisualRest = FTransform(Info.bBall ? (Box.Min.Z < -0.3 * Box.GetSize().Z ? FVector::ZeroVector : -Mid) // a ball drawn round its origin turns round it
			: FVector(-Mid.X, -Mid.Y, -Box.Min.Z - HalfSize().Z));
			if (Info.Kind == ECaveOddity::Beehive)
			{
				VisualRest *= FTransform(Info.MeshTurn); // G-342: its branch lies between his two hands, not in his face
			}
		}
	}
	else
	{
		// The model is not there yet: a ball as big as the body
		Mesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"));
		VisualRest = FTransform(FQuat::Identity, FVector::ZeroVector, HalfSize() / 50.0);
	}
	Visual->SetStaticMesh(Mesh);
	Visual->SetRelativeTransform(VisualRest);
	ShowSecondMesh();
	if (Info.Kind == ECaveOddity::Loot)
	{
		Visual->SetCullDistance(OddLocal::GoodsDrawDistance);
	}
	if (IsLoot())
	{
		Visual->SetCullDistance(OddLocal::LootDrawDistance);
		const ADailyCave* Cave = LootLuck != NoLuck ? ADailyCave::Get(GetWorld()) : nullptr;
		if (UMaterialInstanceDynamic* Look = Cave ? Visual->CreateDynamicMaterialInstance(0) : nullptr)
		{
			Look->SetVectorParameterValue(TEXT("Color"), OddLocal::Worn(Cave->GetFindColor(LootLuck), Wear));
		}
	}
	ShowWear();
}

void ACaveOddity::ShowWear()
{
	UStaticMesh* Mesh = Visual->GetStaticMesh();
	const int32 Lines = FMath::Min<int32>(Wear, MaxWear);
	if (!Mesh || !URYTactileFX::ShowsCosmetics(this) || (Lines == ShownWear && ShownWearOn == Mesh))
	{
		return;
	}
	ShownWear = Lines;
	ShownWearOn = Mesh;
	const ADailyCave* Cave = LootLuck != NoLuck ? ADailyCave::Get(GetWorld()) : nullptr;
	if (UMaterialInstanceDynamic* Look = Cave ? Cast<UMaterialInstanceDynamic>(Visual->GetMaterial(0)) : nullptr)
	{
		Look->SetVectorParameterValue(TEXT("Color"), OddLocal::Worn(Cave->GetFindColor(LootLuck), Wear));
	}
	if (Lines == 0)
	{
		if (CrackLines)
		{
			CrackLines->ClearAllMeshSections();
		}
		return;
	}

	// The model's own triangles say where its surface is; the numbers of the row and the crack make it the same on every machine
	UBodySetup* Setup = Mesh->GetBodySetup();
	if (Setup)
	{
		Setup->CreatePhysicsMeshes(); // there already, but for a model nobody has touched yet
	}
	const FBox Box = Mesh->GetBoundingBox();
	const FVector Mid = Box.GetCenter();
	const FVector Half = Box.GetExtent().ComponentMax(FVector(0.1));
	const double Far = Half.Size() * 1.2;
	auto Surface = [&](const FVector& Dir, FVector& OutAt, FVector& OutUp)
	{
		const FVector Out = (Dir * Half).GetSafeNormal(); // spread over a long model as over a round one
		if (!Setup || Setup->TriMeshGeometries.Num() == 0)
		{
			const FVector Part = Out.GetAbs() / Half;
			OutAt = Mid + Out * (0.93 / FMath::Max(0.001, Part.GetMax()));
			OutUp = Out;
			return true;
		}
		double Nearest = Far;
		for (const Chaos::FTriangleMeshImplicitObjectPtr& Shape : Setup->TriMeshGeometries)
		{
			Chaos::FReal Way = 0.0;
			Chaos::FVec3 At, Up;
			int32 Face = INDEX_NONE;
			if (Shape && Shape->Raycast(Mid + Out * Far, -Out, Far, 0.0, Way, At, Up, Face) && Way < Nearest)
			{
				Nearest = Way;
				OutAt = At;
				OutUp = FVector(Up) * (FVector::DotProduct(FVector(Up), Out) < 0.0 ? -1.0 : 1.0);
			}
		}
		return Nearest < Far;
	};

	const double Unit = 1.0 / FMath::Max(0.001, VisualRest.GetScale3D().GetAbsMax()); // one centimetre in the model's own measure
	const double Wide = Unit * FMath::Clamp(Info.Size.GetMax() * 0.012, 0.2, 0.45);
	TArray<FVector> Points, Ups;
	TArray<int32> Corners;
	for (int32 Line = 0; Line < Lines; ++Line)
	{
		constexpr int32 Steps = 10;
		FRandomStream Rand(static_cast<int32>(FCrc::StrCrc32(*RowName.ToString())) + LootLuck * 31 + Line * 977);
		const float Turn = Line * 137.f + Rand.FRandRange(-25.f, 25.f);
		FVector Before = FVector::ZeroVector, BeforeUp = FVector::UpVector;
		bool bBefore = false;
		for (int32 Step = 0; Step <= Steps; ++Step)
		{
			const float Way = static_cast<float>(Step) / Steps;
			const float Zag = (Step % 2 ? 1.f : -1.f) * Rand.FRandRange(4.f, 11.f);
			// Two run down from the top, the third goes across them
			const FRotator Look = Line < 2 ? FRotator(FMath::Lerp(72.f, -20.f, Way), Turn + Zag, 0.f) : FRotator(18.f + Zag, Turn + 120.f * Way, 0.f);
			FVector At, Up;
			const bool bFound = Surface(Look.Vector(), At, Up);
			const FVector Along = At - Before;
			if (bFound && bBefore && Along.Size() < Half.GetMax() * 0.7) // else it would span a gap in the model
			{
				const FVector Aside = FVector::CrossProduct(Along, Up + BeforeUp).GetSafeNormal();
				const FVector On = Along.GetSafeNormal() * (Wide * 0.5);
				const double Thick = Wide * (1.0 - 0.8 * (Way - 1.0 / Steps)), Thin = Wide * (1.0 - 0.8 * Way);
				const int32 First = Points.Num();
				Points.Append({ Before - On - Aside * Thick, Before - On + Aside * Thick, At + On - Aside * Thin, At + On + Aside * Thin });
				Ups.Append({ BeforeUp, BeforeUp, Up, Up });
				Corners.Append({ First, First + 1, First + 2, First + 2, First + 1, First + 3, First, First + 2, First + 1, First + 2, First + 3, First + 1 }); // seen from both sides
			}
			Before = At;
			BeforeUp = Up;
			bBefore = bFound;
		}
	}
	for (int32 i = 0; i < Points.Num(); ++i)
	{
		Points[i] += Ups[i] * (Unit * 0.12); // just over the surface
	}
	if (!CrackLines)
	{
		CrackLines = NewObject<UProceduralMeshComponent>(this, NAME_None, RF_Transient);
		CrackLines->SetMobility(EComponentMobility::Movable);
		CrackLines->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		CrackLines->SetCanEverAffectNavigation(false);
		CrackLines->SetCastShadow(false);
		CrackLines->SetCullDistance(2500.f);
		CrackLines->SetupAttachment(Visual); // goes with the model, in the hands too
		CrackLines->RegisterComponent();
		if (UMaterialInstanceDynamic* Dark = URYTactileFX::PaintMaterial() ? UMaterialInstanceDynamic::Create(URYTactileFX::PaintMaterial(), this) : nullptr)
		{
			Dark->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.012f, 0.009f, 0.007f));
			CrackLines->SetMaterial(0, Dark);
		}
	}
	CrackLines->CreateMeshSection_LinearColor(0, Points, Corners, Ups, TArray<FVector2D>(), TArray<FLinearColor>(), TArray<FProcMeshTangent>(), false);
}

// =====================================================================================================================
// Who has it; ticking
// =====================================================================================================================

ACH_Prisoner* ACaveOddity::GetHolder() const { return bOnBack ? nullptr : GetKeeper(); }
ACH_Prisoner* ACaveOddity::GetBearer() const { return bOnBack ? GetKeeper() : nullptr; }
ACH_Prisoner* ACaveOddity::GetKeeper() const { return Cast<ACH_Prisoner>(GetAttachParentActor()); }

ACaveOddity* ACaveOddity::CarriedBy(const ACH_Prisoner* Prisoner) { return Prisoner ? Cast<ACaveOddity>(Prisoner->GetCarriedActor()) : nullptr; }

ACaveOddity* ACaveOddity::HelpedBy(const ACH_Prisoner* Prisoner)
{
	if (Prisoner)
	{
		for (const TWeakObjectPtr<ACaveOddity>& Weak : OddLocal::All)
		{
			ACaveOddity* O = Weak.Get();
			if (O && O->Helper == Prisoner)
			{
				return O;
			}
		}
	}
	return nullptr;
}

ACaveOddity* ACaveOddity::SatOn(const ACH_Prisoner* Prisoner)
{
	const USceneComponent* Seat = Prisoner ? Prisoner->GetSeat() : nullptr;
	return Seat ? Cast<ACaveOddity>(Seat->GetOwner()) : nullptr;
}

ACaveOddity* ACaveOddity::SeatInReach(const ACH_Prisoner* Prisoner)
{
	if (OddLocal::All.Num() == 0 || !OddLocal::HandsFree(Prisoner) || Prisoner->GetEquippedToolSlot() != 0 || HelpedBy(Prisoner))
	{
		return nullptr;
	}
	FVector Start, End;
	Prisoner->GetInteractionTrace(Start, End);
	FHitResult Hit;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(OddSeat), false, Prisoner);
	if (!Prisoner->GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params))
	{
		return nullptr;
	}
	ACaveOddity* O = Cast<ACaveOddity>(Hit.GetActor());
	return O && O->HasSeat() && !O->GetHolder() ? O : nullptr;
}

ACaveOddity* ACaveOddity::HelpInReach(const ACH_Prisoner* Prisoner)
{
	if (OddLocal::All.Num() == 0 || !OddLocal::HandsFree(Prisoner) || HelpedBy(Prisoner))
	{
		return nullptr;
	}
	const FVector Eye = Prisoner->GetPawnViewLocation();
	const FVector Look = OddLocal::Aim(Prisoner).Vector();
	for (const TWeakObjectPtr<ACaveOddity>& Weak : OddLocal::All)
	{
		ACaveOddity* O = Weak.Get();
		const ACH_Prisoner* Holder = O && O->GetWorld() == Prisoner->GetWorld() && O->Info.PaceOfTwo > 0.f && !O->Helper ? O->GetHolder() : nullptr;
		if (!Holder || Holder == Prisoner || FVector::Dist2D(Holder->GetActorLocation(), Prisoner->GetActorLocation()) > O->Info.LetGoDistance - 20.f)
		{
			continue;
		}
		const FVector To = O->Centre() - Eye;
		if (To.Size() < 240.0 && FVector::DotProduct(To.GetSafeNormal(), Look) > 0.7)
		{
			return O;
		}
	}
	return nullptr;
}

float ACaveOddity::PaceOf(const ACH_Prisoner* Prisoner)
{
	const float Worn = UCOMP_SeaJunk::PaceOf(Prisoner); // G-165: boots, and teeth in the trouser leg
	if (OddLocal::All.Num() == 0 || !Prisoner)
	{
		return Worn;
	}
	const ACaveOddity* O = CarriedBy(Prisoner);
	if (!O)
	{
		O = HelpedBy(Prisoner);
	}
	if (!O && OnBackOf(Prisoner))
	{
		return BackPace * Worn; // G-198: well slung it is easier to carry than in the arms
	}
	return O ? FMath::Clamp(O->Helper && O->Info.PaceOfTwo > 0.f ? O->Info.PaceOfTwo : O->Info.Pace, 0.05f, 1.5f) * Worn : Worn;
}

void ACaveOddity::SetTickEvery(float Seconds)
{
	if (PrimaryActorTick.TickInterval != Seconds)
	{
		SetActorTickInterval(Seconds);
	}
}

void ACaveOddity::Wake()
{
	const UWorld* World = GetWorld();
	AwakeUntil = (World ? World->GetTimeSeconds() : 0.0) + 1.0;
	if (PrimaryActorTick.TickInterval != 0.f)
	{
		PrimaryActorTick.UpdateTickIntervalAndCoolDown(0.f);
	}
}

float ACaveOddity::WantedTick() const
{
	if (GetKeeper() || bLit || Glow > 0.f || IsValid(Sitter) || LowEye.IsValid() || GetWorld()->GetTimeSeconds() < AwakeUntil || (HasAuthority() && Place != EPlace::Resting))
	{
		return 0.f;
	}
	if (!HasAuthority())
	{
		return 0.25f; // whatever comes from the server wakes it
	}
	switch (Info.Kind)
	{
	case ECaveOddity::Duck:  return 0.07f;
	case ECaveOddity::Gnome: return 0.1f;
	case ECaveOddity::Disco: return 0.15f;
	case ECaveOddity::Soap:  return 0.05f; // G-165: somebody who runs is soon over it
	default:                 return 0.5f;
	}
}

void ACaveOddity::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	NoteHolder(GetKeeper());
	if (HasAuthority())
	{
		ServerTick(DeltaSeconds, GetHolder());
		if (IsActorBeingDestroyed())
		{
			return; // G-156: it flew into a basket or the cart
		}
	}
	else if (GetAttachParentActor())
	{
		NetTime = -1.0; // a position from before must not pull it back when it is let go
	}
	else if (NetTime >= 0.0)
	{
		FollowServer(DeltaSeconds);
	}
	UpdateSeatEye(DeltaSeconds);
	if (URYTactileFX::ShowsCosmetics(this))
	{
		UpdateVisual(DeltaSeconds, GetHolder());
		UpdateLights(DeltaSeconds);
		if (IsJunk())
		{
			UpdateJunk();
		}
		else if (IsShop())
		{
			UpdateShop();
		}
	}
	SetTickEvery(WantedTick());
}

void ACaveOddity::NoteHolder(ACH_Prisoner* Holder)
{
	ACH_Prisoner* Before = LastHolder.Get();
	if (bHadHolder != (Holder != nullptr) || Before != Holder)
	{
		bHadHolder = Holder != nullptr;
		LastHolder = Holder;
		if (Info.Kind == ECaveOddity::Megaphone)
		{
			if (IsValid(Before) && Before->GetVoiceComponent())
			{
				Before->GetVoiceComponent()->SetMegaphone(false, 0.f);
			}
			if (Holder && Holder->GetVoiceComponent())
			{
				Holder->GetVoiceComponent()->SetMegaphone(true, Info.Range);
			}
		}
		Body->SetCollisionEnabled(Holder ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics);
	}
	if (Info.Kind == ECaveOddity::Drum)
	{
		BindSteps(Holder);
	}
}

void ACaveOddity::BindSteps(ACH_Prisoner* Holder)
{
	URYCharacterAnimInstance* Anim = Holder && Holder->GetMesh() ? Cast<URYCharacterAnimInstance>(Holder->GetMesh()->GetAnimInstance()) : nullptr;
	if (Anim == StepAnim.Get())
	{
		return;
	}
	if (URYCharacterAnimInstance* Old = StepAnim.Get())
	{
		Old->OnFootPlant.Remove(StepHandle);
	}
	StepAnim = Anim;
	StepHandle = Anim ? Anim->OnFootPlant.AddUObject(this, &ACaveOddity::OnStep) : FDelegateHandle();
}

void ACaveOddity::OnStep(bool bLeft)
{
	// The feet of the clip beat the drum on every machine, so eye and ear agree; the guards are the server's business (CallGuards)
	const ACH_Prisoner* Holder = GetHolder();
	if (!Holder || !URYTactileFX::ShowsCosmetics(this) || !Holder->GetCharacterMovement() || !Holder->GetCharacterMovement()->IsMovingOnGround())
	{
		return;
	}
	const float Speed = static_cast<float>(Holder->GetVelocity().Size2D());
	if (Speed < 30.f)
	{
		return;
	}
	OddLocal::PlayMade(this, OddLocal::EMade::Drum, Visual->GetComponentLocation(), FMath::GetMappedRangeValueClamped(FVector2D(120.f, 600.f), FVector2D(0.55f, 1.f), Speed),
		bLeft ? 1.f : 1.14f, LoudSound);
	Squash.Kick(-3.f);
}

void ACaveOddity::OnRep_AttachmentReplication()
{
	const FTransform Seen = SeenAt();
	const USceneComponent* Before = Body->GetAttachParent();
	Super::OnRep_AttachmentReplication();
	if (HasActorBegunPlay() && Body->GetAttachParent() && Cast<ATuktuk>(GetAttachParentActor()))
	{
		Glide(Seen, Before == Body->GetAttachParent());
	}
	Wake();
}

FTransform ACaveOddity::SeenAt() const
{
	return bVisualMoved ? VisualRest.Inverse() * Visual->GetComponentTransform() : FTransform(GetActorQuat(), GetActorLocation());
}

void ACaveOddity::Glide(const FTransform& SeenBefore, bool bDown)
{
	const USceneComponent* On = Body->GetAttachParent();
	if (On && URYTactileFX::ShowsCosmetics(this) && FVector::DistSquared(SeenBefore.GetLocation(), GetActorLocation()) > 0.25)
	{
		GlideFrom = SeenBefore.GetRelativeTransform(On->GetComponentTransform());
		GlideFrom.SetScale3D(FVector::OneVector);
		GlideSince = GetWorld()->GetTimeSeconds();
		bGlideDown = bDown;
		Wake();
	}
}

void ACaveOddity::OnRep_ReplicatedMovement()
{
	// Not Super: it would switch this copy's own physics on
	const FRepMovement& Rep = GetReplicatedMovement();
	NetLocation = Rep.Location;
	NetVelocity = Rep.LinearVelocity;
	NetRotation = Rep.Rotation.Quaternion();
	NetTime = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	Wake();
}

void ACaveOddity::PostNetReceive()
{
	Super::PostNetReceive();
	// The engine switches the physics of a client's copy on with the first update it gets
	if (!HasAuthority() && Body->IsSimulatingPhysics())
	{
		Body->SetSimulatePhysics(false);
	}
}

void ACaveOddity::FollowServer(float DeltaSeconds)
{
	const float Since = static_cast<float>(GetWorld()->GetTimeSeconds() - NetTime);
	const FVector Target = NetLocation + NetVelocity * FVector(FMath::Min(Since, 0.12f), FMath::Min(Since, 0.12f), FMath::Min(Since, 0.05f));
	const FVector Here = GetActorLocation();
	if (FVector::DistSquared(Here, Target) > FMath::Square(400.0) || (Since > 0.9f && Here.Equals(Target, 1.0)))
	{
		if (!Here.Equals(Target, 0.01) || !GetActorQuat().Equals(NetRotation, 0.0005))
		{
			SetActorLocationAndRotation(Target, NetRotation);
		}
		return;
	}
	const FVector Along = Since < 0.12f ? FVector(Here + NetVelocity * DeltaSeconds) : Here;
	SetActorLocationAndRotation(FMath::VInterpTo(Along, Target, DeltaSeconds, 14.f), FMath::QInterpTo(GetActorQuat(), NetRotation, DeltaSeconds, 12.f));
}

// =====================================================================================================================
// Pictures and sounds (every machine)
// =====================================================================================================================

FTransform ACaveOddity::HeldAt(const ACH_Prisoner* Holder, bool bOwnView) const
{
	const float Yaw = static_cast<float>(Holder->GetActorRotation().Yaw);
	if (Info.bAtBelly)
	{
		if (IsValid(Helper))
		{
			const FVector A = Holder->GetActorLocation(), B = Helper->GetActorLocation();
			return FTransform(FRotator(0.f, (B - A).Rotation().Yaw, 0.f), (A + B) * 0.5 + FVector(0.0, 0.0, Info.HoldOffset.Z));
		}
		const FRotator Rot(0.f, Yaw, 0.f);
		return FTransform(Rot, Holder->GetActorLocation() + Rot.RotateVector(Info.HoldOffset));
	}
	if (!bOwnView && Holder->GetMesh())
	{
		FTransform InHands = Holder->GetCarryComponent()->HoldInBodyHands(HalfSize()); // G-61
		InHands.AddToTranslation(FVector(0.0, 0.0, -GripLift()));
		return InHands;
	}

	FVector Eye, Unused;
	Holder->GetInteractionTrace(Eye, Unused);
	const FTransform View(OddLocal::Aim(Holder), Eye);
	const float Charge = Holder->GetInteractionComponent() ? Holder->GetInteractionComponent()->GetOddityCharge() : 0.f;
	const float Swing = Holder->GetCarryComponent()->GetThrowCharge(); // G-156: back over the shoulder; only his own machine knows of it
	FVector At = View.TransformPosition(Info.HoldOffset + FVector(-10.0, 0.0, -7.0) * Charge + FVector(-13.0, 5.0, 9.0) * Swing);
	FHitResult Wall;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(OddHeld), false, Holder);
	Params.AddIgnoredActor(this);
	if (GetWorld()->SweepSingleByObjectType(Wall, Eye, At, FQuat::Identity, FCollisionObjectQueryParams(ECC_TO_BITFIELD(ECC_WorldStatic)),
		FCollisionShape::MakeSphere(static_cast<float>(FMath::Clamp(HalfSize().GetMin(), 5.0, 14.0))), Params) && !Wall.bStartPenetrating)
	{
		At = FMath::Lerp(Eye, At, FMath::Max(Wall.Time, 0.6f)); // close to a wall it is held nearer, not inside the wall
	}
	return FTransform(View.GetRotation() * FRotator(16.f * Swing, 0.f, 0.f).Quaternion(), At);
}

FVector ACaveOddity::Centre() const
{
	const ACH_Prisoner* Holder = GetHolder();
	if (!Holder)
	{
		return GetActorLocation();
	}
	return Info.bAtBelly ? HeldAt(Holder, false).GetLocation() : Holder->GetPawnViewLocation() + OddLocal::Aim(Holder).RotateVector(Info.HoldOffset);
}

void ACaveOddity::UpdateVisual(float DeltaSeconds, const ACH_Prisoner* Holder)
{
	if (const ACH_Prisoner* Bearer = GetBearer())
	{
		ShowOnBack(*Bearer); // G-198
		return;
	}
	EndShowOnBack();
	const float Flat = FMath::Clamp(Squash.Update(0.f, DeltaSeconds, 5.f, 0.35f), -0.6f, 0.3f);
	const bool bSquashed = FMath::Abs(Flat) > 0.002f || FMath::Abs(Squash.Velocity) > 0.02f;
	if (bSquashed)
	{
		AwakeUntil = FMath::Max(AwakeUntil, GetWorld()->GetTimeSeconds() + 0.1);
	}
	const bool bOwnView = Holder && Holder->IsLocallyControlled() && !Holder->IsThirdPerson();
	// G-55: the living hands hold every find; the static pair is only the stand-in while their mesh is missing
	URYFirstPersonHands* LivingHands = bOwnView && Holder->GetFirstPersonHands() && Holder->GetFirstPersonHands()->IsUsable() ? Holder->GetFirstPersonHands() : nullptr;
	const bool bArms = bOwnView && !LivingHands && Info.ArmsScale > 0.f && !Info.bAtBelly;
	if (Arms->IsVisible() != bArms)
	{
		Arms->SetVisibility(bArms);
	}
	const USceneComponent* On = Body->GetAttachParent();
	constexpr float GlideTime = 0.24f;
	const float Slid = GlideSince >= 0.0 ? static_cast<float>(GetWorld()->GetTimeSeconds() - GlideSince) / GlideTime : 1.f;
	const bool bGlides = !Holder && On && Slid < 1.f;
	if (GlideSince >= 0.0 && !bGlides)
	{
		GlideSince = -1.0;
		if (bGlideDown && !Holder && On)
		{
			// Every machine sees and hears by itself how it lands; of many at once a few are heard
			static double LastHeard = 0.0;
			if (const double Now = FPlatformTime::Seconds(); Now - LastHeard > 0.06)
			{
				LastHeard = Now;
				URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, GetActorLocation(), 0.3f, FMath::GetMappedRangeValueClamped(FVector2D(2.f, 120.f), FVector2D(1.7f, 0.6f), Info.MassKg));
			}
		}
	}
	if (!Holder && !bSquashed && Glow <= 0.f && !bGlides)
	{
		if (bVisualMoved)
		{
			bVisualMoved = false;
			Visual->SetRelativeTransform(VisualRest);
		}
		return;
	}
	bVisualMoved = true;
	FTransform At = Holder ? HeldAt(Holder, bOwnView) : FTransform(GetActorQuat(), GetActorLocation());
	if (bGlides)
	{
		const FTransform From = GlideFrom * On->GetComponentTransform();
		// Down it falls and is caught; out of the hands it goes over the boards in a small arc
		const float Way = bGlideDown ? FMath::Lerp(Slid * Slid, FMath::SmoothStep(0.f, 1.f, Slid), Slid) : FMath::SmoothStep(0.f, 1.f, Slid);
		const double Arc = bGlideDown ? 0.0 : FMath::Min(24.0, FVector::Dist(From.GetLocation(), At.GetLocation()) * 0.2) * FMath::Sin(UE_PI * Way);
		At = FTransform(FQuat::Slerp(From.GetRotation(), At.GetRotation(), Way), FMath::Lerp(From.GetLocation(), At.GetLocation(), static_cast<double>(Way)) + On->GetUpVector() * Arc);
	}
	if (Holder && Info.bAtBelly)
	{
		// G-61: the hands of one or both bodies go to where it hangs
		for (const ACH_Prisoner* Who : { Holder, static_cast<const ACH_Prisoner*>(Helper.Get()) })
		{
			if (IsValid(Who) && Who->GetCarryComponent()->IsShownOnBody())
			{
				Who->GetCarryComponent()->HoldInBodyHandsAt(HalfSize(), At.GetLocation());
			}
		}
	}
	// Squeezed flat onto its own underside, wider to the sides; the disco ball turns
	const double Down = -HalfSize().Z;
	const FVector Scale(1.0 - Flat * 0.45, 1.0 - Flat * 0.45, 1.0 + Flat);
	const FTransform Shape(FRotator(0.f, Glow > 0.f ? Spin : 0.f, 0.f).Quaternion(), FVector(0.0, 0.0, Down - Down * Scale.Z), Scale);
	Visual->SetWorldTransform(VisualRest * Shape * At);
	if (LivingHands)
	{
		FVector Eye, Unused;
		Holder->GetInteractionTrace(Eye, Unused);
		const FTransform Grip(At.GetRotation(), At.TransformPosition(FVector(0.0, 0.0, GripLift())));
		LivingHands->HoldBetweenHands(Grip.GetRelativeTransform(FTransform(OddLocal::Aim(Holder), Eye)), HalfSize(), 1.f, Info.bBall);
	}
	if (bArms)
	{
		Arms->SetWorldLocationAndRotation(At.GetLocation(), At.GetRotation() * FRotator(0.f, -90.f, 0.f).Quaternion());
	}
}

void ACaveOddity::UpdateLights(float DeltaSeconds)
{
	if (Info.Kind != ECaveOddity::Disco || (!bLit && Glow <= 0.f))
	{
		return;
	}
	Glow = FMath::FInterpConstantTo(Glow, bLit ? 1.f : 0.f, DeltaSeconds, bLit ? 3.f : 1.5f);
	Spin = FMath::Fmod(Spin + Info.TurnSpeed * DeltaSeconds * Glow, 360.f);
	if (Lights.Num() == 0)
	{
		for (int32 i = 0; i < OddLocal::NumLights; ++i)
		{
			USpotLightComponent* L = NewObject<USpotLightComponent>(this);
			L->SetMobility(EComponentMobility::Movable);
			L->SetupAttachment(Body);
			L->SetCastShadows(false);
			L->SetIntensityUnits(ELightUnits::Lumens);
			L->SetLightColor(OddLocal::LightColors[i]);
			L->SetAttenuationRadius(1100.f);
			L->SetInnerConeAngle(5.f);
			L->SetOuterConeAngle(9.f);
			L->SetVolumetricScatteringIntensity(1.5f);
			L->MaxDrawDistance = 5000.f;
			L->MaxDistanceFadeRange = 800.f;
			L->RegisterComponent();
			Lights.Add(L);
		}
	}
	const FVector From = Visual->GetComponentLocation(); // the middle of the ball, without the hook on top
	for (int32 i = 0; i < Lights.Num(); ++i)
	{
		if (USpotLightComponent* L = Lights[i])
		{
			// Three over, three under the ball's middle, the two rings turn against each other
			const bool bUp = i % 2 == 0;
			L->SetVisibility(Glow > 0.f);
			L->SetIntensity(700.f * Glow);
			L->SetWorldLocationAndRotation(From, FRotator((bUp ? 22.f : -24.f) + 9.f * FMath::Sin(FMath::DegreesToRadians(Spin * 2.f + i * 75.f)), (bUp ? Spin : -Spin) + i * 60.f, 0.f));
		}
	}
}

void ACaveOddity::UpdateSeatEye(float DeltaSeconds)
{
	if (!HasSeat())
	{
		return;
	}
	// The eyes of who sits go down with his head, on the server too: [E] looks along this camera (as G-47 does it for the dorm)
	ACH_Prisoner* Low = IsValid(Sitter) && Sitter->GetSeat() == SeatPoint && !Sitter->IsTased() ? Sitter.Get() : nullptr;
	auto CameraOf = [](const ACH_Prisoner* P) -> UCameraComponent*
	{
		TInlineComponentArray<UCameraComponent*> Cameras(P);
		for (UCameraComponent* C : Cameras)
		{
			if (C && C->GetFName() == TEXT("FirstPersonCamera"))
			{
				return C;
			}
		}
		return nullptr;
	};
	if (ACH_Prisoner* Before = LowEye.Get(); Before && Before != Low)
	{
		LowEye.Reset();
		if (UCameraComponent* Camera = IsValid(Before) && !Before->IsTased() && !Before->IsSeated() ? CameraOf(Before) : nullptr)
		{
			Camera->SetRelativeLocation(FVector(0.0, 0.0, 64.0));
		}
	}
	if (Low)
	{
		LowEye = Low;
		if (UCameraComponent* Camera = CameraOf(Low))
		{
			const FVector Eye = OddLocal::SeatEye - FVector(0.0, 0.0, Low->GetDefaultHalfHeight());
			Camera->SetRelativeLocation(FMath::VInterpTo(Camera->GetRelativeLocation(), Eye, DeltaSeconds, 7.f));
		}
	}
}

void ACaveOddity::Multicast_Fx_Implementation(ECaveOddityFx Fx, FVector_NetQuantize At, float Strength)
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	Wake();
	const float Hard = FMath::Clamp(Strength, 0.f, 1.5f);
	ACH_Prisoner* Holder = GetHolder();
	auto Loud = [this, &At](USoundBase* Sound, float Volume, float Pitch)
	{
		if (Sound)
		{
			UGameplayStatics::PlaySoundAtLocation(this, Sound, At, Volume, Pitch, 0.f, LoudSound);
		}
	};
	switch (Fx)
	{
	case ECaveOddityFx::Thud:
		switch (Info.Kind)
		{
		case ECaveOddity::Drum: OddLocal::PlayMade(this, OddLocal::EMade::Drum, At, 0.6f * Hard, 0.8f, LoudSound); break;
		case ECaveOddity::Duck: URYTactileFX::Sound(this, nullptr, ERYProcSfx::Squeak, At, 0.35f * Hard, 1.5f); break;
		default:                URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, At, 0.7f * Hard, FMath::GetMappedRangeValueClamped(FVector2D(2.f, 120.f), FVector2D(1.7f, 0.6f), Info.MassKg)); break;
		}
		if (Info.MassKg > 30.f)
		{
			URYTactileFX::Puff(this, At, FVector::UpVector, FLinearColor(0.36f, 0.26f, 0.18f), 0.8f * Hard);
			URYTactileFX::ShakeNearby(this, At, 500.f, 0.35f * Hard);
		}
		break;
	case ECaveOddityFx::Beat:
		Loud(DrumSound, 1.f, 1.f);
		Squash.Kick(-5.f);
		break;
	case ECaveOddityFx::Honk:
	{
		Loud(HornSound, 1.2f, 1.f);
		Squash.Kick(6.f);
		const FVector Out = Holder ? OddLocal::Aim(Holder).Vector() : GetActorForwardVector();
		FRYBurstParams Air = FRYBurstParams::Steam(12);
		Air.Speed = 900.f;
		Air.ConeDegrees = FMath::Clamp(Info.HalfAngle, 5.f, 60.f);
		Air.SizeCm = 3.f;
		URYTactileFX::Burst(this, At, Out, Air);
		URYTactileFX::ShakeNearby(this, At, Info.Range * 1.5f, 0.6f, Holder);
		URYTactileFX::CameraKick(Holder, FVector(-5.0, 0.0, 0.0), FRotator(2.f, 0.f, 0.f));
		URYTactileFX::FovPunch(Holder, 3.f);
		break;
	}
	case ECaveOddityFx::Squeak:
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Squeak, At, 1.f, FMath::Lerp(0.95f, 1.2f, FMath::FRand()));
		Squash.Kick(-9.f * FMath::Max(0.4f, Hard));
		break;
	case ECaveOddityFx::Squeal:
		OddLocal::PlayMade(this, OddLocal::EMade::Squeal, At, 0.8f, FMath::FRandRange(0.92f, 1.1f), LoudSound);
		URYTactileFX::CameraTremor(Holder, 0.6f);
		break;
	case ECaveOddityFx::Flush:
		OddLocal::PlayMade(this, OddLocal::EMade::Flush, At, 1.f, 1.f, LoudSound);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, At, 0.6f, 0.7f);
		URYTactileFX::Burst(this, At + FVector(0.0, 0.0, 10.0), FVector::UpVector, FRYBurstParams::Splash(6));
		break;
	case ECaveOddityFx::Strike:
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, At, 1.f, 1.f);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Crack, At, 0.9f, 1.3f);
		URYTactileFX::Burst(this, At, FVector::UpVector, FRYBurstParams::Chips(FLinearColor(0.95f, 0.92f, 0.85f), 10));
		URYTactileFX::ShakeNearby(this, At, 400.f, 1.f);
		break;
	case ECaveOddityFx::Sit:
		Loud(PlopSound, 0.8f, 1.f);
		break;
	case ECaveOddityFx::Crack:
	{
		const ADailyCave* Cave = LootLuck != NoLuck ? ADailyCave::Get(GetWorld()) : nullptr;
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Crack, At, 1.f, FMath::GetMappedRangeValueClamped(FVector2D(1.f, 12.f), FVector2D(1.5f, 0.95f), Info.MassKg));
		URYTactileFX::Burst(this, At, FVector::UpVector, FRYBurstParams::Chips(Cave ? Cave->GetFindColor(LootLuck) : FLinearColor(0.7f, 0.62f, 0.5f), 9));
		break;
	}
	case ECaveOddityFx::Swing:
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Pump, At, 0.5f, 1.7f);
		break;
	case ECaveOddityFx::Catch:
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, At, 0.45f, 1.7f);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Rustle, At, 0.8f, 1.2f);
		Squash.Kick(-4.f);
		break;
	case ECaveOddityFx::Boom: // G-165
	{
		OddLocal::PlayMade(this, OddLocal::EMade::Boom, At, 1.5f, 1.f, LoudSound);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Crack, At, 1.f, 0.6f);
		URYTactileFX::Flash(this, At + FVector(0.0, 0.0, 40.0), FLinearColor(1.f, 0.55f, 0.18f), 25000.f, 1400.f, 0.35f);
		FRYBurstParams Fire = FRYBurstParams::Sparks(26);
		Fire.Speed = 900.f;
		URYTactileFX::Burst(this, At, FVector::UpVector, Fire);
		FRYBurstParams Cloud = FRYBurstParams::Smoke(FLinearColor(0.03f, 0.03f, 0.03f), 16);
		Cloud.Speed = 380.f;
		Cloud.SizeCm = 34.f;
		URYTactileFX::Burst(this, At, FVector::UpVector, Cloud);
		URYTactileFX::Burst(this, At, FVector::UpVector, FRYBurstParams::DustRing(FLinearColor(0.3f, 0.26f, 0.2f), 20));
		URYTactileFX::ShakeNearby(this, At, Info.Range * 3.f, 2.f);
		break;
	}
	case ECaveOddityFx::Geyser: // G-165: the sea has swallowed it
	{
		OddLocal::PlayMade(this, OddLocal::EMade::Boom, At, 0.8f, 0.7f, LoudSound);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Splash, At, 1.f, 0.55f);
		FRYBurstParams Water = FRYBurstParams::Splash(30);
		Water.Speed = 1100.f;
		Water.ConeDegrees = 16.f;
		Water.SizeCm = 9.f;
		Water.Life = 1.6f;
		URYTactileFX::Burst(this, At, FVector::UpVector, Water);
		URYTactileFX::Burst(this, At, FVector::UpVector, FRYBurstParams::DustRing(FLinearColor(0.8f, 0.9f, 0.95f), 20));
		URYTactileFX::ShakeNearby(this, At, 1500.f, 0.6f);
		break;
	}
	case ECaveOddityFx::Splash: // G-236: Strength = how large it is
	{
		FRYBurstParams Drops = FRYBurstParams::Splash(FMath::RoundToInt32(10.f + 16.f * Strength));
		Drops.SizeCm = 3.f + 4.f * Strength;
		Drops.Speed = 260.f + 260.f * Strength;
		Drops.ConeDegrees = 45.f;
		Drops.Life = 0.8f;
		URYTactileFX::Burst(this, At, FVector::UpVector, Drops);
		URYTactileFX::Sound(this, URYTactileFX::FindSound(TEXT("/Game/Audio/Environment/SC_Fish_Splash.SC_Fish_Splash")), ERYProcSfx::Splash, At, 0.45f + 0.45f * Strength, 1.15f - 0.35f * Strength);
		break;
	}
	case ECaveOddityFx::Slip: // G-165
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Squeak, At, 1.f, 1.7f);
		URYTactileFX::Burst(this, At, FVector::UpVector, FRYBurstParams::Steam(8));
		break;
	}
}

// =====================================================================================================================
// Prompts
// =====================================================================================================================

ERYUse ACaveOddity::GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const
{
	return ERYUse::Take;
}

bool ACaveOddity::FindHandsUse(const ACH_Prisoner* Prisoner, ERYUse& OutUse)
{
	if (!Prisoner || (OddLocal::All.Num() == 0 && !UCOMP_SeaJunk::AnyWorn()))
	{
		return false;
	}
	if (const ACaveOddity* O = CarriedBy(Prisoner))
	{
		AActor* Goal = nullptr;
		const EGoal At = O->GoalOf(Prisoner, Goal);
		if (At == EGoal::Station)
		{
			return false;
		}
		OutUse = O->IsBasket() && (At == EGoal::Fill || At == EGoal::QuotaBox) ? ERYUse::Use : ERYUse::Take;
		return true;
	}
	OutUse = SatOn(Prisoner) ? ERYUse::Ride : ERYUse::Take;
	return HelpedBy(Prisoner) || SatOn(Prisoner) || CatchInReach(Prisoner) || HelpInReach(Prisoner) || UCOMP_SeaJunk::CanPull(Prisoner);
}

FText ACaveOddity::GetInteractPrompt_Implementation() const
{
	const APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
	const ACH_Prisoner* Me = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	if (!OddLocal::HandsFree(Me) || GetKeeper())
	{
		return FText::GetEmpty();
	}
	const FString Name = Upper(GetFindName());
	if (IsTool() && OwnsTool(Me, Info.ToolSlot))
	{
		return FText::FromString(FString::Printf(TEXT("SENDE VAR: %s"), *Name));
	}
	if (!HasSeat())
	{
		return RYUseKeys::Line(ERYUse::Take, TEXT("AL: ") + Name);
	}
	if (IsValid(Sitter))
	{
		return FText::FromString(FString::Printf(TEXT("%s DOLU"), *Name));
	}
	return FText::FromString(FString::Printf(TEXT("[E] KALDIR: %s   %s"), *Name, Me->GetEquippedToolSlot() == 0 ? TEXT("[F] OTUR") : TEXT("(ELİN BOŞKEN [F]: OTUR)"))); // G-293
}

FText ACaveOddity::HandsPrompt(const ACH_Prisoner* Prisoner)
{
	if (!Prisoner || (OddLocal::All.Num() == 0 && !UCOMP_SeaJunk::AnyWorn()))
	{
		return FText::GetEmpty();
	}
	if (const ACaveOddity* O = CarriedBy(Prisoner); O && O->IsGoodsPiece())
	{
		if (const ACaveHopper* Into = O->Goods.ItemId == FName(TEXT("Stone")) ? HopperInReach(Prisoner) : nullptr; Into && Into->Room() > 0)
		{
			return FText::FromString(FString::Printf(TEXT("[E] HAZNEYE KOY: %s"), *Upper(O->GetFindName()))); // G-230: how full it is one sees
		}
		return O->GoodsPrompt(Prisoner);
	}
	if (const ACaveOddity* O = CarriedBy(Prisoner); O && O->IsLoot())
	{
		const ACaveHopper* Into = HopperInReach(Prisoner);
		FString Pocket;
		FInventoryItemData Item;
		const ADailyCave* Cave = ADailyCave::Get(Prisoner->GetWorld());
		if (AActor* Goal = nullptr; !Into && O->GoalOf(Prisoner, Goal) != EGoal::None)
		{
			return O->GoodsPrompt(Prisoner);
		}
		if (O->LootLuck != NoLuck && Cave && Cave->MakeFind(O->LootLuck, Item) && !IsGoods(Item))
		{
			Pocket = Prisoner->GetStashComponent()->HasRoomFor(Item) ? TEXT("   [SOL TIK] CEBE AT") : TEXT("   CEBİN DOLU");
		}
		return FText::FromString((Into && Into->Room() > 0 ? FString::Printf(TEXT("[E] HAZNEYE KOY: %s"), *Upper(O->GetFindName()))
			: FString::Printf(TEXT("[E] YERE BIRAK: %s%s"), *Upper(O->GetFindName()), Into ? TEXT("   HAZNE DOLU") : TEXT(""))) + Pocket);
	}
	if (const ACaveOddity* O = CarriedBy(Prisoner))
	{
		const ADailyCave* Cave = ADailyCave::Get(Prisoner->GetWorld());
		if (CartForToilet(Prisoner))
		{
			return FText::FromString(FString::Printf(TEXT("[E] VAGONA KOY: %s"), *Upper(O->GetFindName()))); // G-241
		}
		if (FVector At; TuktukForFind(Prisoner, At))
		{
			return FText::FromString(FString::Printf(TEXT("[E] TUKTUKA KOY: %s"), *Upper(O->GetFindName()))); // G-265
		}
		if (Cave && !O->IsJunk() && !O->IsShop() && ADailyCave::IsAtQuotaStand(Prisoner))
		{
			return FText::FromString(FString::Printf(TEXT("[E] SAT: %s (+$%d)"), *Upper(O->GetFindName()), O->GetValue()));
		}
		const TCHAR* More = TEXT("");
		switch (O->Info.Kind)
		{
		case ECaveOddity::Drum:       More = TEXT("   [SOL TIK] ÇAL"); break;
		case ECaveOddity::Horn:       More = TEXT("   [SOL TIK] ÜFLE"); break;
		case ECaveOddity::Megaphone:  More = TEXT("   [SOL TIK] CIZIRDAT   (SESİN TÜM ADADA)"); break;
		case ECaveOddity::Duck:       More = TEXT("   [SOL TIK] SIK"); break;
		case ECaveOddity::Bowling:    More = Prisoner->GetInteractionComponent()->GetOddityCharge() > 0.f ? TEXT("   [SOL TIK] BIRAK VE YUVARLA") : TEXT("   [SOL TIK] BASILI TUT: YUVARLA"); break;
		case ECaveOddity::GoldToilet: More = IsValid(O->Helper) ? TEXT("") : TEXT("   (ÇOK AĞIR: BİRİ DİĞER UCUNDAN TUTSUN)"); break;
		case ECaveOddity::AlarmClock: More = O->bLit ? TEXT("") : TEXT("   [SOL TIK] KUR"); break; // G-240
		case ECaveOddity::YellowBoot: More = TEXT("   [SOL TIK] GİY"); break; // G-165
		case ECaveOddity::Undies:
		case ECaveOddity::DiverHelmet:
		case ECaveOddity::SwimRing:   More = TEXT("   [SOL TIK] BİRİNE GEÇİR"); break;
		default: break;
		}
		const TCHAR* Bag = TEXT("");
		if (FInventoryItemData Item; AsBagItem(O->RowName, O->Wear, Item)) // G-174
		{
			Bag = Prisoner->GetStashComponent()->HasRoomFor(Item) ? TEXT("   [SAĞ TIK] ÇANTAYA AT") : TEXT("   ÇANTAN DOLU");
		}
		return FText::FromString(FString::Printf(TEXT("[E] YERE BIRAK: %s%s%s"), *Upper(O->GetFindName()), More, Bag));
	}
	if (HelpedBy(Prisoner))
	{
		return FText::FromString(TEXT("[E] UCUNU BIRAK"));
	}
	if (SatOn(Prisoner))
	{
		return RYUseKeys::Line(ERYUse::Ride, TEXT("KALK   [SOL TIK] SİFONU ÇEK"));
	}
	if (const ACaveOddity* O = CatchInReach(Prisoner))
	{
		return RYUseKeys::Line(ERYUse::Take, TEXT("YAKALA: ") + Upper(O->GetFindName())); // G-156
	}
	if (const ACaveOddity* O = HelpInReach(Prisoner))
	{
		return FText::FromString(FString::Printf(TEXT("[E] DİĞER UCUNDAN TUT: %s"), *Upper(O->GetFindName())));
	}
	return UCOMP_SeaJunk::PullPrompt(Prisoner); // G-165
}

// =====================================================================================================================
// Server: hands
// =====================================================================================================================

void ACaveOddity::Interact_Implementation(AController* Interactor)
{
	// Who: the controller's own prisoner, on his feet with both hands free. How far: the server's own trace found it, and he must
	// stand near it. How often: once per third of a second.
	ACH_Prisoner* Who = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	const double Now = GetWorld()->GetTimeSeconds();
	if (!HasAuthority() || !Who || !OddLocal::HandsFree(Who) || HelpedBy(Who) || GetKeeper() || Now < NextInteract
		|| FVector::Dist(Who->GetActorLocation(), GetActorLocation()) > 330.0)
	{
		return;
	}
	NextInteract = Now + 0.35;
	if (IsValid(Sitter))
	{
		OddLocal::Tell(Who, TEXT("Dolu! Önce kalkması lazım."), ENotifySeverity::Warning);
		return;
	}
	if (IsTool())
	{
		TakeTool(Who); // can destroy this
		return;
	}
	PickUp(Who);
}

bool ACaveOddity::HandleInteract(ACH_Prisoner* Prisoner)
{
	// Who: the caller is the prisoner's own component. How far: his own hands or seat; HelpInReach measures the rest on the server.
	// How often: NextInteract of the find.
	if (!Prisoner || !Prisoner->HasAuthority())
	{
		return false;
	}
	const double Now = Prisoner->GetWorld()->GetTimeSeconds();
	auto TooSoon = [Now](ACaveOddity* O)
	{
		if (Now < O->NextInteract)
		{
			return true;
		}
		O->NextInteract = Now + 0.35;
		return false;
	};
	if (ACaveOddity* O = CarriedBy(Prisoner); O && O->IsGoodsPiece())
	{
		AActor* Goal = nullptr;
		if (O->GoalOf(Prisoner, Goal) == EGoal::Station)
		{
			return false; // the grill or the furnace takes it out of his hands (UCOMP_PrisonerStash::TakeItem)
		}
		if (!TooSoon(O))
		{
			ACaveHopper* Into = O->Goods.ItemId == FName(TEXT("Stone")) ? HopperInReach(Prisoner) : nullptr;
			if (Into && O->GoInto(Into, Prisoner)) // a stone that has been outside goes back into the cart like the others
			{
				return true;
			}
			O->UseGoods(Prisoner); // can destroy it. Nothing of O after this
		}
		return true;
	}
	if (ACaveOddity* O = CarriedBy(Prisoner))
	{
		if (!TooSoon(O))
		{
			ADailyCave* Cave = ADailyCave::Get(Prisoner->GetWorld());
			if (O->IsLoot())
			{
				ACaveHopper* Into = HopperInReach(Prisoner);
				if (AActor* Goal = nullptr; !Into && O->GoalOf(Prisoner, Goal) == EGoal::Station)
				{
					return false; // ore into the furnace
				}
				if (!Into || !O->GoInto(Into, Prisoner))
				{
					O->UseGoods(Prisoner); // into the quota box, or down. Can destroy it
				}
			}
			else if (ABrakeCart* Cart = CartForToilet(Prisoner)) // G-241
			{
				O->StowAt(Cart->GetChassis(), Cart->PlaceForToilet(O->HalfSize().Z));
				O->Multicast_Fx(ECaveOddityFx::Thud, O->GetActorLocation(), 0.8f);
			}
			else if (FVector At; ATuktuk* Tuktuk = TuktukForFind(Prisoner, At)) // G-265
			{
				if (Tuktuk->Stow(O, Tuktuk->IsInside(At) ? &At : nullptr))
				{
					O->Multicast_Fx(ECaveOddityFx::Thud, O->GetActorLocation(), 0.8f);
				}
				else
				{
					OddLocal::Tell(Prisoner, TEXT("Tuktukta buna yer yok."), ENotifySeverity::Warning);
				}
			}
			else if (Cave && !O->IsJunk() && !O->IsShop() && ADailyCave::IsAtQuotaStand(Prisoner))
			{
				Cave->SellOddity(O, Prisoner); // destroys it: EndPlay frees the hands. Nothing of O after this
			}
			else
			{
				if (O->IsJunk() && ADailyCave::IsAtQuotaStand(Prisoner))
				{
					OddLocal::Tell(Prisoner, TEXT("Buna kimse para vermez.")); // G-165
				}
				O->PutDown();
			}
		}
		return true;
	}
	if (ACaveOddity* O = HelpedBy(Prisoner))
	{
		if (!TooSoon(O))
		{
			O->Helper = nullptr;
			O->ForceNetUpdate();
		}
		return true;
	}
	if (ACaveOddity* O = SatOn(Prisoner))
	{
		if (!TooSoon(O))
		{
			O->StandUp(Prisoner);
		}
		return true;
	}
	if (ACaveOddity* O = CatchInReach(Prisoner)) // G-156: measured on the server's own flying piece
	{
		if (!TooSoon(O))
		{
			O->CatchBy(Prisoner);
		}
		return true;
	}
	if (ACaveOddity* O = HelpInReach(Prisoner))
	{
		if (!TooSoon(O))
		{
			O->TakeOtherSide(Prisoner);
		}
		return true;
	}
	return UCOMP_SeaJunk::HandlePull(Prisoner); // G-165: what a friend cannot get off by himself
}

ACaveHopper* ACaveOddity::HopperInReach(const ACH_Prisoner* Prisoner)
{
	const ADailyCave* Cave = Prisoner ? ADailyCave::Get(Prisoner->GetWorld()) : nullptr;
	ACaveHopper* Hopper = Cave ? Cave->GetHopper() : nullptr;
	if (!Hopper || !Hopper->IsOpen())
	{
		return nullptr;
	}
	const FVector Front = Prisoner->GetActorLocation() + FRotator(0.f, OddLocal::Aim(Prisoner).Yaw, 0.f).Vector() * 70.0;
	const FVector At = Hopper->GetActorLocation();
	return FVector::Dist2D(Front, At) < Cave->GetSettings().LoadReach && FMath::Abs(Front.Z - At.Z) < 200.0 ? Hopper : nullptr;
}

void ACaveOddity::PickUp(ACH_Prisoner* Prisoner)
{
	if (bSunk)
	{
		return;
	}
	if (Prisoner->GetEquippedToolSlot() != 0)
	{
		Prisoner->GetToolsComponent()->Server_EquipToolSlot(0); // both hands are needed
	}
	WakeAbove();
	LeaveBed();
	Body->SetSimulatePhysics(false);
	if (GetAttachParentActor())
	{
		DetachFromActor(FDetachmentTransformRules::KeepWorldTransform); // off the cage or the cart
	}
	Prisoner->GetCarryComponent()->AttachCheckedActor(this);
	if (Prisoner->GetCarriedActor() != this)
	{
		Loosen(FVector::ZeroVector);
		return;
	}
	Place = EPlace::Carried;
	RaiseBasket(Prisoner->GetToolLevel(UCOMP_PrisonerTools::Basket));
	Helper = nullptr;
	HeldSince = GetWorld()->GetTimeSeconds();
	bHandled = true;
	bThrown = bLetGo = false;
	LastHands = Prisoner;
	HolderSpot = Prisoner->GetActorLocation();
	HolderYaw = static_cast<float>(Prisoner->GetActorRotation().Yaw);
	NoteHolder(Prisoner);
	SetNetUpdateFrequency(10.f);
	Wake();
	ForceNetUpdate();
	switch (Info.Kind)
	{
	case ECaveOddity::Megaphone:  OddLocal::Tell(Prisoner, TEXT("Megafon elinde: konuşursan seni tüm ada duyar!"), ENotifySeverity::Warning); break;
	case ECaveOddity::Drum:       OddLocal::Tell(Prisoner, TEXT("Her adımda çalar... gardiyanlar da duyar!"), ENotifySeverity::Warning); break;
	case ECaveOddity::GoldToilet: OddLocal::Tell(Prisoner, TEXT("Altın klozet çok ağır! Vagona koyup yukarı çıkarın, tuktukla kota yerine götürün. Orada satılır.")); break;
	case ECaveOddity::SeaMine:    OddLocal::Tell(Prisoner, TEXT("TİK TAK! Hemen denize fırlat!"), ENotifySeverity::Danger); break; // G-165
	case ECaveOddity::SmokeBomb:  OddLocal::Tell(Prisoner, TEXT("Duman bombası elinde: fırlat, düştüğü yeri duman kaplasın.")); break; // G-240
	case ECaveOddity::Beehive:    OddLocal::Tell(Prisoner, TEXT("Arı kovanı elinde: fırlat, düştüğü yerdekini arılar kovalasın.")); break; // G-342
	case ECaveOddity::Sock:       OddLocal::Tell(Prisoner, TEXT("Kokusu üstüne siniyor... Gardiyan bile yaklaşmaz!"), ENotifySeverity::Warning); break;
	default: break;
	}
}

void ACaveOddity::TakeOtherSide(ACH_Prisoner* Prisoner)
{
	if (Prisoner->GetEquippedToolSlot() != 0)
	{
		Prisoner->GetToolsComponent()->Server_EquipToolSlot(0);
	}
	Helper = Prisoner;
	Wake();
	ForceNetUpdate();
	OddLocal::Tell(Prisoner, TEXT("Tuttun! Birbirinizden uzaklaşmayın."), ENotifySeverity::Success);
	OddLocal::Tell(GetHolder(), TEXT("Biri diğer ucundan tuttu, şimdi daha hafif!"), ENotifySeverity::Success);
}

void ACaveOddity::Release()
{
	Helper = nullptr;
	ACH_Prisoner* Holder = GetHolder();
	bOnBack = false; // G-198
	if (IsValid(Holder) && Holder->GetCarriedActor() == this)
	{
		Holder->GetCarryComponent()->Server_DropCarriedActor();
	}
	if (GetAttachParentActor())
	{
		DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	}
	SetReplicateMovement(true);
	NoteHolder(nullptr);
}

void ACaveOddity::PutDown(const ACH_Prisoner* From, bool bAtFeet)
{
	const ACH_Prisoner* Holder = From ? From : GetKeeper();
	const ACH_Prisoner* Other = Helper;
	if (Holder)
	{
		HolderSpot = Holder->GetActorLocation();
		HolderYaw = static_cast<float>(Holder->GetActorRotation().Yaw);
	}
	const FVector Half = HalfSize();
	const FVector Middle = Other && Holder ? HeldAt(Holder, false).GetLocation() : FVector::ZeroVector;
	FTransform Aimed;
	UPrimitiveComponent* AimedFloor = nullptr;
	const bool bAimed = Holder && Info.Kind == ECaveOddity::Loot && OddLocal::CanHold(Holder) && AimedSpot(Holder, Aimed, AimedFloor, bAtFeet);
	Release();
	if (bAimed)
	{
		SetActorLocationAndRotation(Aimed.GetLocation(), Aimed.GetRotation(), false, nullptr, ETeleportType::TeleportPhysics);
		if (AimedFloor)
		{
			Rest(AimedFloor);
		}
		else
		{
			Loosen(FVector::ZeroVector);
		}
		Multicast_Fx(ECaveOddityFx::Thud, GetActorLocation(), 0.5f);
		ForceNetUpdate();
		return;
	}

	FCollisionQueryParams Params(SCENE_QUERY_STAT(OddDown), false, this);
	Params.AddIgnoredActor(Holder);
	Params.AddIgnoredActor(Other);
	const FCollisionShape Box = FCollisionShape::MakeBox(Half * 0.94);
	FCollisionQueryParams Room(SCENE_QUERY_STAT(OddRoom), false, this);
	if (!Info.bBlocksPeople)
	{
		Room = Params; // what blocks people may not be put down onto the two who carried it either
	}
	FTransform At;
	UPrimitiveComponent* Floor = nullptr;
	auto Try = [&](const FVector& Over, float Yaw)
	{
		FHitResult Down, Wall;
		const FQuat Rot = FRotator(0.f, Yaw, 0.f).Quaternion();
		if (Floor || GetWorld()->LineTraceSingleByChannel(Wall, HolderSpot, Over, ECC_WorldStatic, Params)
			|| !GetWorld()->LineTraceSingleByChannel(Down, Over, Over - FVector(0.0, 0.0, 260.0), ECC_WorldStatic, Params) || Down.ImpactNormal.Z < 0.7 || Cast<APawn>(Down.GetActor()))
		{
			return;
		}
		const FVector Mid = Down.ImpactPoint + FVector(0.0, 0.0, Half.Z);
		if (!GetWorld()->OverlapBlockingTestByChannel(Mid + FVector(0.0, 0.0, Half.Z * 0.12 + 2.0), Rot, ECC_Pawn, Box, Room))
		{
			At = FTransform(Rot, Mid);
			Floor = Down.GetComponent();
		}
	};
	if (!Middle.IsZero())
	{
		Try(Middle, HolderYaw);
	}
	for (const float Turn : { 0.f, 35.f, -35.f, 80.f, -80.f, 180.f })
	{
		for (const double Gap : { 26.0, 8.0 })
		{
			Try(HolderSpot + FRotator(0.f, HolderYaw + Turn, 0.f).Vector() * (34.0 + Half.X + Gap), HolderYaw);
		}
	}
	if (Floor)
	{
		SetActorLocationAndRotation(At.GetLocation(), At.GetRotation(), false, nullptr, ETeleportType::TeleportPhysics);
		Rest(Floor);
	}
	else
	{
		// No room, or he hangs in the air: it falls where he is
		SetActorLocationAndRotation(HolderSpot, FRotator(0.f, HolderYaw, 0.f), false, nullptr, ETeleportType::TeleportPhysics);
		Loosen(FVector::ZeroVector);
	}
	Multicast_Fx(ECaveOddityFx::Thud, GetActorLocation() - FVector(0.0, 0.0, Half.Z), 0.6f);
	ForceNetUpdate();
}

void ACaveOddity::Loosen(const FVector& Velocity)
{
	LeaveBed();
	if (GetAttachParentActor())
	{
		DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	}
	Place = EPlace::Loose;
	bThrown = false;
	LooseSince = GetWorld()->GetTimeSeconds();
	StillFor = 0.f;
	Body->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	Body->SetSimulatePhysics(true);
	Body->WakeRigidBody();
	Body->SetPhysicsLinearVelocity(Velocity);
	Body->SetPhysicsAngularVelocityInDegrees(FVector::ZeroVector);
	SetNetUpdateFrequency(30.f);
	Wake();
	ForceNetUpdate();
}

void ACaveOddity::Rest(UPrimitiveComponent* Floor)
{
	Place = EPlace::Resting;
	bThrown = false;
	StillFor = 0.f;
	FloorMissing = 0;
	NextFloorCheck = GetWorld()->GetTimeSeconds() + OddLocal::FloorEvery;
	Body->SetSimulatePhysics(false);
	if (Info.bUpright)
	{
		SetActorRotation(FRotator(0.f, GetActorRotation().Yaw, 0.f), ETeleportType::TeleportPhysics);
	}
	UPrimitiveComponent* Carrier = CarrierOf(Floor);
	if (ATuktuk* Tuktuk = Carrier ? Cast<ATuktuk>(Carrier->GetOwner()) : nullptr; Tuktuk && Tuktuk->IsOnWheels())
	{
		// G-102: whatever comes to lie on it - on the open tailgate or a seat too - is stowed tidily on the bed
		const FVector At = GetActorLocation();
		if (!Tuktuk->HasRoom() || !Tuktuk->Stow(this, &At))
		{
			Tuktuk->PutBeside(this);
		}
		return;
	}
	if (AFishScale* Scale = Carrier ? Cast<AFishScale>(Carrier->GetOwner()) : nullptr)
	{
		// G-166: whatever is dropped or thrown onto it lies on the pan and is weighed; one thing at a time
		if (!Scale->LayOn(this, nullptr))
		{
			Scale->PutBeside(this);
		}
		return;
	}
	if (Sink()) // G-236
	{
		return;
	}
	bLetGo = false;
	if (Carrier)
	{
		// It goes along with the elevator, the cart or the tuktuk; the attachment is replicated
		CarrierUp = Carrier->GetUpVector();
		AttachToComponent(Carrier, FAttachmentTransformRules::KeepWorldTransform);
	}
	else if (!USeaWaterLibrary::IsPointInWater(this, GetActorLocation()))
	{
		SafeSpot = GetActorLocation();
	}
	else if (IsJunk() && bHandled)
	{
		SetActorHiddenInGame(true); // G-165: back to where it came from, and nobody misses it
		SetLifeSpan(0.3f);
		return;
	}
	else if (!IsInShallows())
	{
		// Not thrown there by anybody (a shock, a boat that left, a basket or a tool): back to the last dry place: back to the last dry place
		SetActorLocation(SafeSpot + FVector(0.0, 0.0, 10.0), false, nullptr, ETeleportType::TeleportPhysics);
		Loosen(FVector::ZeroVector);
		return;
	}
	SetNetUpdateFrequency(Info.Kind == ECaveOddity::Gnome ? 10.f : Info.Kind == ECaveOddity::Dentures && bLit ? 20.f : 2.f);
	ForceNetUpdate();
}

bool ACaveOddity::IsInShallows() const
{
	const FVector At = GetActorLocation();
	float SeaZ = 0.f;
	if (!USeaWaterLibrary::GetWaterSurfaceAt(this, At, SeaZ))
	{
		return false;
	}
	FHitResult Ground;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(OddShallows), false, this);
	return GetWorld()->LineTraceSingleByChannel(Ground, FVector(At.X, At.Y, SeaZ - 1.0), FVector(At.X, At.Y, SeaZ - OddLocal::Shallow), ECC_WorldStatic, Params)
		&& Ground.ImpactNormal.Z > 0.5 && !Cast<APawn>(Ground.GetActor());
}

void ACaveOddity::LetGo(const ACH_Prisoner* Who)
{
	const FVector Middle = Who->GetActorLocation();
	const FVector Ahead = FRotator(0.f, Who->GetActorRotation().Yaw, 0.f).Vector();
	const FVector Front = Middle + Ahead * (50.0 + HalfSize().X);
	float SeaZ = 0.f;
	FHitResult Floor;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(OddLetGo), false, this);
	Params.AddIgnoredActor(Who);
	const bool bSeaAhead = !IsBasket() && !IsTool() && !IsValid(Helper) && USeaWaterLibrary::GetWaterSurfaceAt(this, Front, SeaZ)
		&& !GetWorld()->LineTraceSingleByChannel(Floor, Front, FVector(Front.X, Front.Y, FMath::Min(Front.Z, static_cast<double>(SeaZ)) - OddLocal::Shallow), ECC_WorldStatic, Params)
		&& ClearWay(Who, Middle, Front).Equals(Front, 1.0);
	if (bSeaAhead)
	{
		LetFall(Who, Ahead * 150.0);
		Multicast_Fx(ECaveOddityFx::Swing, GetActorLocation(), 0.6f);
	}
	else
	{
		PutDown(nullptr, true);
	}
	bLetGo = Place == EPlace::Loose; // laid down it has come to rest already
}

bool ACaveOddity::Sink()
{
	const FVector At = GetActorLocation();
	if (bSunk || !bLetGo || IsBasket() || IsTool() || !USeaWaterLibrary::IsPointInWater(this, At) || IsInShallows())
	{
		return bSunk;
	}
	bSunk = true;
	bThrown = false;
	Place = EPlace::Loose;
	Body->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
	Body->SetSimulatePhysics(true);
	Body->SetLinearDamping(OddLocal::SinkDamping);
	float SeaZ = static_cast<float>(At.Z);
	USeaWaterLibrary::GetWaterSurfaceAt(this, At, SeaZ);
	Multicast_Fx(ECaveOddityFx::Splash, FVector(At.X, At.Y, SeaZ + 2.0), static_cast<float>(FMath::Clamp(HalfSize().Size() / 60.0, 0.2, 1.0)));
	SetNetUpdateFrequency(30.f);
	SetLifeSpan(OddLocal::SinkSeconds);
	Wake();
	ForceNetUpdate();
	return true;
}

bool ACaveOddity::FindFloor(FHitResult& OutHit) const
{
	FCollisionQueryParams Params(SCENE_QUERY_STAT(OddFloor), false, this);
	Params.AddIgnoredActor(Sitter);
	const FVector From = GetActorLocation();
	return GetWorld()->LineTraceSingleByChannel(OutHit, From, From - FVector(0.0, 0.0, Body->Bounds.BoxExtent.Z + 14.0), ECC_WorldStatic, Params) && !Cast<APawn>(OutHit.GetActor());
}

// =====================================================================================================================
// Server: every frame, or a few times a second while it lies still
// =====================================================================================================================

void ACaveOddity::ServerTick(float DeltaSeconds, ACH_Prisoner* Holder)
{
	if (bSunk)
	{
		return; // G-236
	}
	if (Info.Kind == ECaveOddity::Disco)
	{
		TickLamp();
	}
	if (IsJunk() && TickJunk(Holder)) // G-165
	{
		return;
	}
	if (IsShop() && TickShop()) // G-240
	{
		return;
	}
	if (bOnBack && TickOnBack()) // G-198
	{
		return;
	}
	if (Holder)
	{
		HolderSpot = Holder->GetActorLocation();
		HolderYaw = static_cast<float>(Holder->GetActorRotation().Yaw);
		if (Holder->GetCarriedActor() != this || !OddLocal::CanHold(Holder))
		{
			if (Holder->GetCarriedActor() == this && (Holder->IsTased() || Holder->IsGettingUp()) && CanWear())
			{
				LetFall(Holder, Holder->GetVelocity() * 0.5); // G-156: nobody lays anything down with a shock in his arms
			}
			else
			{
				PutDown();
			}
			return;
		}
		if (Helper)
		{
			if (!IsValid(Helper) || !OddLocal::HandsFree(Helper))
			{
				Helper = nullptr;
				ForceNetUpdate();
			}
			else if (FVector::Dist2D(Helper->GetActorLocation(), HolderSpot) > Info.LetGoDistance || FMath::Abs(Helper->GetActorLocation().Z - HolderSpot.Z) > 150.0)
			{
				OddLocal::Tell(Helper, TEXT("Çok uzaklaştınız, elinizden kaydı!"), ENotifySeverity::Warning);
				OddLocal::Tell(Holder, TEXT("Çok uzaklaştınız, elinizden kaydı!"), ENotifySeverity::Warning);
				PutDown();
				return;
			}
		}
		if (Info.Kind == ECaveOddity::Drum)
		{
			CallGuards(Holder);
		}
		return;
	}
	switch (Place)
	{
	case EPlace::Carried: PutDown(); break; // he left the game, or another rule took it out of his hands
	case EPlace::Loose:   TickLoose(DeltaSeconds); break;
	case EPlace::Resting: TickResting(DeltaSeconds); break;
	}
}

void ACaveOddity::NewSafeSpot(const FVector& Where, bool bGoThere)
{
	SafeSpot = Where;
	if (bGoThere)
	{
		SetActorLocation(Where, false, nullptr, ETeleportType::TeleportPhysics);
		Loosen(FVector::ZeroVector);
	}
}

void ACaveOddity::TickLoose(float DeltaSeconds)
{
	const FVector At = GetActorLocation();
	if (bThrown)
	{
		const FVector From = FlewFrom;
		FlewFrom = At;
		if (IsJunk() && (ReachTarget(At) || HitSomebody(From, At))) // G-165
		{
			return; // it is on somebody
		}
		if (LandIn(From, At))
		{
			return; // it is gone
		}
	}
	if (Sink())
	{
		return;
	}
	if (At.Z < SafeSpot.Z - OddLocal::LostDepth)
	{
		SetActorLocationAndRotation(SafeSpot + FVector(0.0, 0.0, 10.0), FRotator(0.f, GetActorRotation().Yaw, 0.f), false, nullptr, ETeleportType::TeleportPhysics);
		Loosen(FVector::ZeroVector);
		return;
	}
	if (Info.bUpright)
	{
		const FVector Turning = Body->GetPhysicsAngularVelocityInDegrees();
		Body->SetPhysicsAngularVelocityInDegrees(FVector(0.0, 0.0, Turning.Z));
	}
	if (Info.Kind == ECaveOddity::Bowling)
	{
		TickBowling();
	}

	const double LooseFor = GetWorld()->GetTimeSeconds() - LooseSince;
	const double Speed = Body->GetPhysicsLinearVelocity().Size();
	StillFor = Speed < (LooseFor > 12.0 ? 45.0 : 9.0) ? StillFor + DeltaSeconds : 0.f;
	if (StillFor > 0.5f)
	{
		FHitResult Floor;
		const bool bFloor = FindFloor(Floor);
		if (bFloor || StillFor > 1.5f)
		{
			if (bFloor && Info.bUpright)
			{
				SetActorLocation(FVector(At.X, At.Y, Floor.ImpactPoint.Z + HalfSize().Z), false, nullptr, ETeleportType::TeleportPhysics);
			}
			Rest(bFloor ? Floor.GetComponent() : nullptr);
		}
	}
}

void ACaveOddity::TickResting(float DeltaSeconds)
{
	const double Now = GetWorld()->GetTimeSeconds();
	const USceneComponent* On = Body->GetAttachParent();
	if (On && !On->GetOwner()->IsA<ATuktuk>() && FVector::DotProduct(On->GetUpVector(), CarrierUp) < 0.8) // G-90: the tuktuk climbs hills, and throws its load off itself
	{
		if (IsValid(Sitter))
		{
			StandUp(Sitter);
		}
		Loosen(FVector::ZeroVector); // the cart tips over
		return;
	}
	if (Sitter)
	{
		if (!IsValid(Sitter) || Sitter->GetSeat() != SeatPoint)
		{
			Sitter = nullptr; // gone without getting up: sent to the cell, left the game
			ForceNetUpdate();
		}
		else if (Sitter->IsTased())
		{
			StandUp(Sitter);
		}
		return;
	}
	const ATuktuk* Tuktuk = On ? Cast<ATuktuk>(On->GetOwner()) : nullptr;
	const bool bStowed = (Tuktuk && Tuktuk->IsOnWheels()) // G-102: the tuktuk itself keeps its load in order (ATuktuk::Restack)
		|| (HasSeat() && On && On->GetOwner()->IsA<ABrakeCart>()); // G-241: the tub holds it
	if (!bStowed && Now >= NextFloorCheck)
	{
		NextFloorCheck = Now + OddLocal::FloorEvery;
		FHitResult Floor;
		FloorMissing = FindFloor(Floor) ? 0 : FloorMissing + 1;
		if (FloorMissing >= 2)
		{
			Loosen(FVector::ZeroVector); // what it lay on is gone, or it was put somewhere else
			return;
		}
	}
	if (Info.Kind == ECaveOddity::Duck)
	{
		TickDuck();
	}
	else if (Info.Kind == ECaveOddity::Gnome && !bStowed)
	{
		TickGnome(DeltaSeconds);
	}
	else if (Info.Kind == ECaveOddity::Soap) // G-165
	{
		TickSoap();
	}
	else if (Info.Kind == ECaveOddity::Dentures && !On)
	{
		TickDentures(DeltaSeconds);
	}
}

void ACaveOddity::TickDuck()
{
	const FVector At = GetActorLocation();
	const double Top = At.Z + HalfSize().Z;
	double Hard = -1.0;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		const UCapsuleComponent* Capsule = It->GetCapsuleComponent();
		if (!Capsule || It->IsSeated() || It->IsAdminSpectating() || FVector::Dist2D(It->GetActorLocation(), At) > HalfSize().X + 20.0)
		{
			continue;
		}
		const double Feet = It->GetActorLocation().Z - Capsule->GetScaledCapsuleHalfHeight();
		if (Feet < Top + 20.0 && Feet > Top - 50.0)
		{
			Hard = FMath::Max(Hard, 0.5 + It->GetVelocity().Size() / 700.0);
		}
	}
	const bool bNow = Hard > 0.0;
	if (bNow && !bTrodden)
	{
		Multicast_Fx(ECaveOddityFx::Squeak, At, static_cast<float>(Hard));
	}
	bTrodden = bNow;
}

bool ACaveOddity::IsLookedAt(const ACH_Prisoner* By, const FVector& At, float Range, float HalfAngle, const AActor* AlsoIgnore) const
{
	const FVector Eye = By->GetPawnViewLocation();
	const FVector To = At - Eye;
	if (To.SizeSquared() > FMath::Square(Range) || FVector::DotProduct(To.GetSafeNormal(), OddLocal::Aim(By).Vector()) < FMath::Cos(FMath::DegreesToRadians(HalfAngle)))
	{
		return false;
	}
	FCollisionQueryParams Params(SCENE_QUERY_STAT(OddLooked), false, this);
	Params.AddIgnoredActor(By);
	Params.AddIgnoredActor(AlsoIgnore);
	return !GetWorld()->LineTraceTestByChannel(Eye, At, ECC_Visibility, Params);
}

void ACaveOddity::TickGnome(float DeltaSeconds)
{
	const FVector At = GetActorLocation();
	const FVector Face = At + FVector(0.0, 0.0, HalfSize().Z * 0.6);
	const ACH_Prisoner* Nearest = nullptr;
	double Best = Info.Range;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (It->IsAdminSpectating())
		{
			continue;
		}
		if (const double Far = FVector::Dist(It->GetActorLocation(), At); Far < Best)
		{
			Best = Far;
			Nearest = *It;
		}
	}
	if (!Nearest)
	{
		return;
	}
	const float Yaw = static_cast<float>(GetActorRotation().Yaw);
	const float Wanted = static_cast<float>((Nearest->GetActorLocation() - At).Rotation().Yaw);
	if (FMath::Abs(FMath::FindDeltaAngleDegrees(Yaw, Wanted)) < 2.f)
	{
		return;
	}
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (!It->IsAdminSpectating() && IsLookedAt(*It, Face, Info.Range * 1.5f, Info.HalfAngle, nullptr))
		{
			return; // it never moves while somebody watches
		}
	}
	SetActorRotation(FRotator(0.f, FMath::FixedTurn(Yaw, Wanted, Info.TurnSpeed * DeltaSeconds), 0.f), ETeleportType::TeleportPhysics);
}

void ACaveOddity::TickLamp()
{
	const double Now = GetWorld()->GetTimeSeconds();
	if (Now < NextLampCheck)
	{
		return;
	}
	NextLampCheck = Now + 0.15;
	const FVector At = Centre();
	const ACH_Prisoner* Holder = GetHolder();
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		// The beam only has to touch its edge
		const float Edge = static_cast<float>(FMath::RadiansToDegrees(FMath::Atan(HalfSize().Z / FMath::Max(1.0, FVector::Dist(It->GetPawnViewLocation(), At)))));
		if (It->IsFlashlightOn() && IsLookedAt(*It, At, Info.Range, Info.HalfAngle + Edge, Holder))
		{
			LitUntil = Now + 0.7;
			break;
		}
	}
	if (const bool bNow = Now < LitUntil; bNow != bLit)
	{
		bLit = bNow;
		Wake();
		ForceNetUpdate();
	}
}

void ACaveOddity::CallGuards(const ACH_Prisoner* Holder)
{
	const double Now = GetWorld()->GetTimeSeconds();
	if (Now < NextAlarm || Holder->GetVelocity().Size2D() < 60.0 || !Holder->GetCharacterMovement() || !Holder->GetCharacterMovement()->IsMovingOnGround())
	{
		return;
	}
	NextAlarm = Now + FMath::Max(1.f, Info.Cooldown);
	if (AAI_GuardPatrol::CallToNoise(GetWorld(), Holder->GetActorLocation(), Info.Range, Info.GuardsCalled) > 0)
	{
		OddLocal::Tell(Holder, TEXT("Gardiyanlar trampeti duydu, bakmaya geliyorlar!"), ENotifySeverity::Warning);
	}
}

void ACaveOddity::TickBowling()
{
	const FVector Velocity = Body->GetPhysicsLinearVelocity();
	const double Speed = Velocity.Size2D();
	if (Speed < FMath::Max(50.f, Info.HitSpeed))
	{
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	const FVector At = GetActorLocation();
	const FVector Way = Velocity.GetSafeNormal2D();
	const FVector Across = FVector::CrossProduct(FVector::UpVector, Way);
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		const UCapsuleComponent* Capsule = It->GetCapsuleComponent();
		const FVector Off = It->GetActorLocation() - At;
		if (!Capsule || It->IsSeated() || It->IsTased() || It->IsAdminSpectating() || FMath::Abs(Off.Z) > Capsule->GetScaledCapsuleHalfHeight() + HalfSize().Z
			|| Off.Size2D() > Capsule->GetScaledCapsuleRadius() + HalfSize().X + 12.0 || (*It == Thrower.Get() && Now - LooseSince < 0.7))
		{
			continue;
		}
		double& Last = KnockedAt.FindOrAdd(*It, -100.0);
		if (Now - Last < 1.2)
		{
			continue;
		}
		Last = Now;
		const double Side = FVector::DotProduct(Off, Across) < 0.0 ? -1.0 : 1.0;
		It->LaunchCharacter(Way * Speed * 0.45 + Across * Side * 170.0 + FVector(0.0, 0.0, Info.Lift), true, true);
		KnockFrom(*It);
		OddLocal::Tell(*It, TEXT("STRIKE! Bowling topu seni devirdi."), ENotifySeverity::Danger);
		if (Thrower.IsValid() && Thrower.Get() != *It)
		{
			OddLocal::Tell(Thrower.Get(), TEXT("STRIKE!"), ENotifySeverity::Success);
		}
		Multicast_Fx(ECaveOddityFx::Strike, It->GetActorLocation() - FVector(0.0, 0.0, 50.0), 1.f);
		Body->SetPhysicsLinearVelocity(Velocity * 0.8);
	}
}

void ACaveOddity::OnBodyHit(UPrimitiveComponent* HitComponent, AActor* OtherActor, UPrimitiveComponent* OtherComp, FVector NormalImpulse, const FHitResult& Hit)
{
	const double Now = GetWorld()->GetTimeSeconds();
	if (Place != EPlace::Loose || !Body->IsSimulatingPhysics())
	{
		return; // what lies still has no mass to ask for
	}
	if ((Info.Kind == ECaveOddity::SmokeBomb || Info.Kind == ECaveOddity::Beehive) && bThrown && HasAuthority())
	{
		bBurst = true; // G-240, G-342
		return;
	}
	const double Change = NormalImpulse.Size() / FMath::Max(0.01f, Body->GetMass()); // speed the hit took or gave, cm/s
	if (bHandled && Wear < MaxWear && Info.BreakSpeed > 0.f && Change > Info.BreakSpeed && Now >= NextCrack && CanWear())
	{
		CrackOnce(Hit.ImpactPoint); // G-156
	}
	if (Change < 110.0 || Now < NextThud)
	{
		return;
	}
	NextThud = Now + 0.15;
	Multicast_Fx(ECaveOddityFx::Thud, Hit.ImpactPoint, static_cast<float>(FMath::Clamp(Change / 500.0, 0.25, 1.0)));
	if (bThrown && Thrower.IsValid() && HeardThrow < ThrownAt)
	{
		HeardThrow = ThrownAt; // G-171: where it first comes down
		UCOMP_PrisonerWatch::MakeNoise(this, const_cast<ACH_Prisoner*>(Thrower.Get()), Hit.ImpactPoint, ERYNoise::Throw);
	}
}

// =====================================================================================================================
// Server: the use key
// =====================================================================================================================

bool ACaveOddity::HandleUse(ACH_Prisoner* Prisoner, float Charge)
{
	// Who: the caller is the prisoner's own component; only what he carries, sits on, or can sit down on. How far: SeatInReach traces
	// on the server. How often: the row's cooldown, kept by the find.
	if (!Prisoner || !Prisoner->HasAuthority() || OddLocal::All.Num() == 0)
	{
		return false;
	}
	ACaveOddity* Carried = CarriedBy(Prisoner);
	ACaveOddity* Seat = Carried ? nullptr : SatOn(Prisoner);
	ACaveOddity* O = Carried ? Carried : (Seat ? Seat : SeatInReach(Prisoner));
	const double Now = Prisoner->GetWorld()->GetTimeSeconds();
	if (!O || Now < O->NextUse || (Carried && !OddLocal::CanHold(Prisoner)))
	{
		return false;
	}
	O->NextUse = Now + FMath::Max(0.15f, O->Info.Kind == ECaveOddity::Drum ? 0.8f : O->Info.Cooldown);
	if (Carried && O->IsGoodsPiece())
	{
		O->GutFish(Prisoner); // can destroy it. Nothing of O after this
		return false;
	}
	if (Carried && O->IsLoot())
	{
		O->Pocket(Prisoner); // can destroy it. Nothing of O after this
		return false;
	}
	if (Carried)
	{
		const bool bBowling = O->Info.Kind == ECaveOddity::Bowling;
		O->Use(Prisoner, Charge); // can destroy it. Nothing of O after this
		return bBowling;
	}
	if (Seat)
	{
		O->Multicast_Fx(ECaveOddityFx::Flush, O->GetActorLocation(), 1.f);
		return false;
	}
	O->NextUse = Now + 0.4; // sitting down is no flush
	O->SitDown(Prisoner);
	return false;
}

void ACaveOddity::Use(ACH_Prisoner* Prisoner, float Charge)
{
	switch (Info.Kind)
	{
	case ECaveOddity::Drum:
		Multicast_Fx(ECaveOddityFx::Beat, Centre(), 1.f);
		break;
	case ECaveOddity::Horn:
		Blow(Prisoner);
		break;
	case ECaveOddity::Megaphone:
		Multicast_Fx(ECaveOddityFx::Squeal, Centre(), 1.f);
		break;
	case ECaveOddity::Duck:
		Multicast_Fx(ECaveOddityFx::Squeak, Centre(), 1.f);
		break;
	case ECaveOddity::Bowling:
		Roll(Prisoner, Charge);
		break;
	case ECaveOddity::AlarmClock: // G-240
		if (const double Now = GetWorld()->GetTimeSeconds(); bLit || Now < NextAlarm)
		{
			OddLocal::Tell(Prisoner, bLit ? TEXT("Saat zaten kurulu.") : TEXT("Zemberek sıkıştı, biraz bekle."));
		}
		else
		{
			bLit = true;
			Called = 0;
			BangAt = static_cast<float>(ServerNow() + FWatchRulesRow::Get().ClockDelay);
			Multicast_Fx(ECaveOddityFx::Swing, Centre(), 1.f);
			OddLocal::Tell(Prisoner, FString::Printf(TEXT("Saat kuruldu: %d saniye sonra çalacak. Bir yere bırak ve uzaklaş!"), FMath::RoundToInt(FWatchRulesRow::Get().ClockDelay)), ENotifySeverity::Warning);
			ForceNetUpdate();
		}
		break;
	case ECaveOddity::YellowBoot: // G-165
		if (UCOMP_SeaJunk* On = UCOMP_SeaJunk::Of(Prisoner); On && On->PutOn(ECaveOddity::YellowBoot))
		{
			Destroy(); // EndPlay frees the hands
		}
		else
		{
			OddLocal::Tell(Prisoner, TEXT("İki ayağında da çizme var!"));
		}
		break;
	case ECaveOddity::Undies:
	case ECaveOddity::DiverHelmet:
	case ECaveOddity::SwimRing:
		PutOnAimed(Prisoner);
		break;
	default:
		break;
	}
}

void ACaveOddity::Pocket(ACH_Prisoner* Prisoner)
{
	UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
	const ADailyCave* Cave = ADailyCave::Get(GetWorld());
	FInventoryItemData Item;
	const bool bFind = AsBagItem(RowName, Wear, Item); // G-174: the duck and the other small finds
	if (!Stash || (!bFind && (!Cave || LootLuck == NoLuck || !Cave->MakeFind(LootLuck, Item) || IsGoods(Item))))
	{
		return; // stone and plain ore go to the cart only
	}
	if (!Stash->HasRoomFor(Item))
	{
		OddLocal::Tell(Prisoner, TEXT("Cebinde yer yok."), ENotifySeverity::Warning);
		return;
	}
	OddLocal::GiveWear(Item, Wear);
	Stash->AddContrabandItem(Item);
	Destroy(); // EndPlay frees the hands
	URYGuardDirectorSubsystem::EvaluateContrabandPocket(Prisoner->GetWorld(), Prisoner, Item); // G-156: tells him how it went, and a guard who saw it reacts
}

void ACaveOddity::Blow(ACH_Prisoner* Prisoner)
{
	const FVector Eye = Prisoner->GetPawnViewLocation();
	const FVector Out = OddLocal::Aim(Prisoner).Vector();
	const double Edge = FMath::Cos(FMath::DegreesToRadians(Info.HalfAngle));
	Multicast_Fx(ECaveOddityFx::Honk, Centre() + Out * HalfSize().X, 1.f);
	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		ACharacter* Person = *It;
		ACH_Prisoner* Mate = Cast<ACH_Prisoner>(Person);
		if (Person == Prisoner || (!Mate && !Person->IsA<AAI_GuardPatrol>()) || (Mate && (Mate->IsSeated() || Mate->IsTased() || Mate->IsAdminFlying())))
		{
			continue;
		}
		const FVector To = Person->GetActorLocation() - Eye;
		const double Far = To.Size();
		// Right in front of the bell the angle to a body's middle says little
		if (Far > Info.Range || (FVector::DotProduct(To.GetSafeNormal(), Out) < Edge && !(Far < 130.0 && FVector::DotProduct(To.GetSafeNormal2D(), Out.GetSafeNormal2D()) > 0.5)))
		{
			continue;
		}
		FCollisionQueryParams Params(SCENE_QUERY_STAT(OddBlow), false, this);
		Params.AddIgnoredActor(Prisoner);
		Params.AddIgnoredActor(Person);
		if (GetWorld()->LineTraceTestByChannel(Eye, Person->GetActorLocation(), ECC_Visibility, Params))
		{
			continue; // behind a wall
		}
		const double Part = 1.0 - 0.5 * Far / FMath::Max(1.f, Info.Range);
		Person->LaunchCharacter(To.GetSafeNormal2D() * Info.Force * Part + FVector(0.0, 0.0, Info.Lift * Part), true, true);
		OddLocal::Tell(Mate, TEXT("DAAAT! Trompet seni uçurdu."), ENotifySeverity::Warning);
		KnockFrom(Mate);
	}
}

void ACaveOddity::Roll(ACH_Prisoner* Prisoner, float Charge)
{
	// The client measured the hold; it cannot be longer than the ball has been in the hands
	const double Now = GetWorld()->GetTimeSeconds();
	const float Most = static_cast<float>(Now - HeldSince) / GetChargeTime() + 0.1f;
	const float Power = FMath::Clamp(FMath::Min(Charge, Most), 0.f, 1.f);
	const FVector Way = FRotator(0.f, OddLocal::Aim(Prisoner).Yaw, 0.f).Vector();
	const float Radius = static_cast<float>(HalfSize().Z);
	const UCapsuleComponent* Capsule = Prisoner->GetCapsuleComponent();
	const FVector Low = Prisoner->GetActorLocation() - FVector(0.0, 0.0, (Capsule ? Capsule->GetScaledCapsuleHalfHeight() : 88.f) - Radius - 12.f);

	Release();
	FVector From = Low + Way * (34.0 + Radius + 10.0);
	FHitResult Wall;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(OddRoll), false, this);
	Params.AddIgnoredActor(Prisoner);
	const FCollisionObjectQueryParams Solid(ECC_TO_BITFIELD(ECC_WorldStatic) | ECC_TO_BITFIELD(ECC_WorldDynamic));
	if (GetWorld()->SweepSingleByObjectType(Wall, Low, From, FQuat::Identity, Solid, FCollisionShape::MakeSphere(Radius), Params))
	{
		From = Wall.bStartPenetrating ? Prisoner->GetActorLocation() : FVector(Wall.Location);
	}
	SetActorLocation(From, false, nullptr, ETeleportType::TeleportPhysics);
	const float Speed = FMath::Lerp(Info.WeakForce, Info.Force, Power);
	Loosen(Way * Speed + FVector(Prisoner->GetVelocity().X, Prisoner->GetVelocity().Y, 0.0) * 0.4);
	// It rolls from the first moment on
	Body->SetPhysicsAngularVelocityInRadians(FVector::CrossProduct(FVector::UpVector, Way) * (Speed / FMath::Max(1.f, Radius)));
	Thrower = Prisoner;
	KnockedAt.Reset();
	Multicast_Fx(ECaveOddityFx::Thud, From, 0.7f);
}

// =====================================================================================================================
// G-156: cracks, throwing and catching
// =====================================================================================================================

int32 ACaveOddity::WornValue(int32 Value, int32 InWear) { return FMath::RoundToInt(Value * (1.0 - 0.25 * FMath::Clamp(InWear, 0, MaxWear))); }

const TCHAR* ACaveOddity::WearWords(int32 InWear)
{
	return InWear <= 0 ? TEXT("") : InWear == 1 ? TEXT(", çatlak") : InWear == 2 ? TEXT(", çok çatlak") : TEXT(", kırık dökük");
}

bool ACaveOddity::CanWear() const
{
	FInventoryItemData Item;
	return Info.BreakSpeed > 0.f && !IsBasket() && !IsTool() && !AsGoods(Item);
}

void ACaveOddity::SetWear(int32 NewWear)
{
	if (!HasAuthority())
	{
		return;
	}
	ApplyRow(); // what it is must be known, begun play or not
	const uint8 Now = static_cast<uint8>(CanWear() ? FMath::Clamp(NewWear, 0, MaxWear) : 0);
	if (Now != Wear)
	{
		Wear = Now;
		ShowWear();
		ForceNetUpdate();
	}
}

void ACaveOddity::CrackOnce(const FVector& At)
{
	NextCrack = GetWorld()->GetTimeSeconds() + OddLocal::CrackEvery;
	SetWear(Wear + 1);
	Multicast_Fx(ECaveOddityFx::Crack, At, 1.f);
	ACH_Prisoner* Who = IsValid(LastHands.Get()) ? LastHands.Get() : nullptr;
	UCOMP_PrisonerWatch::MakeNoise(this, Who, At, ERYNoise::GoodsBreak);
	OddLocal::Tell(Who, FString::Printf(TEXT("%s: değeri artık %%%d."), *GetFindName(), WornValue(100, Wear)), ENotifySeverity::Warning);
}

FVector ACaveOddity::ClearWay(const ACH_Prisoner* Who, const FVector& From, const FVector& To) const
{
	FHitResult Wall;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(OddWay), false, this);
	Params.AddIgnoredActor(Who);
	const FCollisionObjectQueryParams Solid(ECC_TO_BITFIELD(ECC_WorldStatic) | ECC_TO_BITFIELD(ECC_WorldDynamic));
	const FCollisionShape Ball = FCollisionShape::MakeSphere(static_cast<float>(FMath::Clamp(HalfSize().GetMin(), 4.0, 16.0)));
	if (!GetWorld()->SweepSingleByObjectType(Wall, From, To, FQuat::Identity, Solid, Ball, Params))
	{
		return To;
	}
	return Wall.bStartPenetrating ? From : FVector(Wall.Location);
}

void ACaveOddity::LetFall(const ACH_Prisoner* From, const FVector& Velocity)
{
	const FRotator Facing(0.f, From->GetActorRotation().Yaw, 0.f);
	const FVector Middle = From->GetActorLocation();
	Release();
	SetActorLocationAndRotation(ClearWay(From, Middle, Middle + Facing.Vector() * (30.0 + HalfSize().X) + FVector(0.0, 0.0, 25.0)), Facing, false, nullptr, ETeleportType::TeleportPhysics);
	Loosen(Velocity);
}

void ACaveOddity::KnockFrom(ACH_Prisoner* Who)
{
	ACaveOddity* O = Who && Who->HasAuthority() ? CarriedBy(Who) : nullptr;
	if (O && O->CanWear())
	{
		O->LetFall(Who, Who->GetVelocity() * 0.5 + FVector(0.0, 0.0, 60.0));
		OddLocal::Tell(Who, TEXT("Elinden fırladı!"), ENotifySeverity::Warning);
	}
}

bool ACaveOddity::CanBeThrown() const { return Info.ThrowSpeed > 0.f && Info.PaceOfTwo <= 0.f && !IsBasket() && !IsTool(); }

bool ACaveOddity::HandleThrow(ACH_Prisoner* Prisoner, float HoldSeconds)
{
	// Who, how often: UCOMP_PrisonerCarry::Server_ThrowHeld; only what is in his own hands. How far: from there, the way the server sees him look
	ACaveOddity* O = Prisoner && Prisoner->HasAuthority() ? CarriedBy(Prisoner) : nullptr;
	if (!O || !O->CanBeThrown() || !OddLocal::CanHold(Prisoner))
	{
		return false;
	}
	// The client measured the hold; it cannot be longer than the piece has been in the hands
	const float Most = static_cast<float>(O->GetWorld()->GetTimeSeconds() - O->HeldSince) + 0.1f;
	return O->Throw(Prisoner, FMath::GetMappedRangeValueClamped(FVector2f(ThrowHoldLeast, ThrowHoldFull), FVector2f(0.f, 1.f), FMath::Min(HoldSeconds, Most)));
}

bool ACaveOddity::Throw(ACH_Prisoner* Prisoner, float Power)
{
	const FRotator Aim = OddLocal::Aim(Prisoner);
	const FQuat Facing = FRotator(0.f, Aim.Yaw, 0.f).Quaternion();
	const FVector Eye = Prisoner->GetPawnViewLocation();
	const FVector From = ClearWay(Prisoner, Eye, Eye + Aim.RotateVector(Info.HoldOffset));
	FCollisionQueryParams Params(SCENE_QUERY_STAT(OddThrow), false, this);
	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		Params.AddIgnoredActor(*It); // G-236: a friend beside him is no wall
	}
	if (GetWorld()->OverlapBlockingTestByChannel(From, Facing, ECC_WorldStatic, FCollisionShape::MakeBox(HalfSize() * 0.85), Params))
	{
		return false; // a long log right before a wall: it would start inside it
	}
	Release();
	SetActorLocationAndRotation(From, Facing, false, nullptr, ETeleportType::TeleportPhysics);
	const UCharacterMovementComponent* Move = Prisoner->GetCharacterMovement();
	const FVector Feet = Prisoner->GetActorLocation() - FVector(0.0, 0.0, Prisoner->GetSimpleCollisionHalfHeight() - 4.0);
	if (Move && Move->IsMovingOnGround() && !USeaWaterLibrary::IsPointInWater(this, Feet))
	{
		SafeSpot = Prisoner->GetActorLocation(); // where it comes back to when it gets lost below the ground
	}
	const FVector Way = (Aim.Vector() + FVector(0.0, 0.0, 0.1)).GetSafeNormal(); // a hand's breadth over where he looks: it falls on the way
	const FVector Run(Prisoner->GetVelocity().X, Prisoner->GetVelocity().Y, 0.0);
	Loosen(Way * Info.ThrowSpeed * FMath::Lerp(0.45f, 1.f, Power) + Run * 0.5);
	if (!Info.bUpright)
	{
		Body->SetPhysicsAngularVelocityInDegrees(Facing.GetRightVector() * 160.0);
	}
	bThrown = bLetGo = true;
	FlewFrom = From;
	NextInteract = 0.0; // a friend may take it out of the air at once
	NoteThrown(Prisoner);
	Multicast_Fx(ECaveOddityFx::Swing, From, 1.f);
	return true;
}

void ACaveOddity::NoteThrown(const ACH_Prisoner* By)
{
	Thrower = By;
	ThrownAt = GetWorld()->GetTimeSeconds();
}

bool ACaveOddity::IsFlying(FVector& OutVelocity) const
{
	if (HasAuthority())
	{
		OutVelocity = Place == EPlace::Loose && Body->IsSimulatingPhysics() ? Body->GetPhysicsLinearVelocity() : FVector::ZeroVector;
	}
	else
	{
		OutVelocity = NetTime >= 0.0 && !GetAttachParentActor() && GetWorld()->GetTimeSeconds() - NetTime < 0.4 ? NetVelocity : FVector::ZeroVector;
	}
	return OutVelocity.SizeSquared() > FMath::Square(OddLocal::FlyingSpeed);
}

ACaveOddity* ACaveOddity::CatchInReach(const ACH_Prisoner* Prisoner)
{
	// With a tool in the hand nobody catches: the pieces that jump out of the rock would be in the miner's way
	if (OddLocal::All.Num() == 0 || !OddLocal::HandsFree(Prisoner) || Prisoner->GetEquippedToolSlot() != 0)
	{
		return nullptr;
	}
	const UWorld* World = Prisoner->GetWorld();
	const FVector Chest = Prisoner->GetActorLocation() + FVector(0.0, 0.0, 30.0);
	const FVector Ahead = FRotator(0.f, OddLocal::Aim(Prisoner).Yaw, 0.f).Vector();
	ACaveOddity* Found = nullptr;
	double Best = OddLocal::CatchReach;
	for (const TWeakObjectPtr<ACaveOddity>& Weak : OddLocal::All)
	{
		ACaveOddity* O = Weak.Get();
		FVector Velocity;
		if (!O || O->GetWorld() != World || !O->CanBeThrown() || !O->IsFlying(Velocity)
			|| (O->Thrower == Prisoner && World->GetTimeSeconds() - O->ThrownAt < OddLocal::OwnThrowWait))
		{
			continue;
		}
		// The key takes a moment to get to the server: what was in reach a tenth of a second ago still is
		const FVector At = O->GetActorLocation();
		const FVector To = FMath::ClosestPointOnSegment(Chest, At - Velocity * 0.12, At + Velocity * 0.04) - Chest;
		const double Far = To.Size();
		if (Far > Best || (To.Size2D() > 60.0 && FVector::DotProduct(To.GetSafeNormal2D(), Ahead) < 0.25))
		{
			continue;
		}
		FCollisionQueryParams Params(SCENE_QUERY_STAT(OddCatch), false, Prisoner);
		Params.AddIgnoredActor(O);
		if (!World->LineTraceTestByObjectType(Chest, Chest + To, FCollisionObjectQueryParams(ECC_WorldStatic), Params)) // not through a wall
		{
			Best = Far;
			Found = O;
		}
	}
	return Found && !HelpedBy(Prisoner) ? Found : nullptr;
}

void ACaveOddity::CatchBy(ACH_Prisoner* Prisoner)
{
	const ACH_Prisoner* From = bThrown ? Thrower.Get() : nullptr;
	Thrower.Reset();
	PickUp(Prisoner);
	if (GetHolder() != Prisoner)
	{
		return;
	}
	Multicast_Fx(ECaveOddityFx::Catch, Centre(), 1.f);
	OddLocal::Tell(Prisoner, TEXT("Yakaladın: ") + GetFindName(), ENotifySeverity::Success);
	if (IsValid(From) && From != Prisoner)
	{
		OddLocal::Tell(From, TEXT("Arkadaşın havada yakaladı!"), ENotifySeverity::Success);
	}
}

bool ACaveOddity::GoInto(ACaveHopper* Into, ACH_Prisoner* Who)
{
	const int32 Have = IsGoodsPiece() ? FMath::Max(1, Goods.Quantity) : LootStone;
	int32 Left = Have;
	if (!Into->TakePiece(Who, Left, LootLuck, Wear))
	{
		return false;
	}
	if (IsGoodsPiece())
	{
		TakeGoods(Have - Left); // can destroy it
	}
	else if (Left > 0)
	{
		LootStone = static_cast<uint8>(Left); // the rest found no room
		ApplyRow();
		ForceNetUpdate();
	}
	else
	{
		Destroy(); // EndPlay frees the hands
	}
	return true;
}

// =====================================================================================================================
// Server: the golden seat
// =====================================================================================================================

void ACaveOddity::SitDown(ACH_Prisoner* Prisoner)
{
	if (Place != EPlace::Resting || GetHolder())
	{
		return; // it still wobbles
	}
	if (IsValid(Sitter) && Sitter->GetSeat() == SeatPoint)
	{
		OddLocal::Tell(Prisoner, TEXT("Dolu! Sıranı bekle."), ENotifySeverity::Warning);
		return;
	}
	Prisoner->SitInSeat(SeatPoint, ERYSeatPose::Toilet);
	if (Prisoner->GetSeat() != SeatPoint)
	{
		return;
	}
	Sitter = Prisoner;
	Wake();
	ForceNetUpdate();
	Multicast_Fx(ECaveOddityFx::Sit, GetActorLocation(), 1.f);
	OddLocal::Tell(Prisoner, TEXT("Saf altın... biraz soğuk ama krallar gibi."));
}

void ACaveOddity::StandUp(ACH_Prisoner* Prisoner)
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World || !IsValid(Prisoner) || Prisoner->GetSeat() != SeatPoint)
	{
		return;
	}
	Sitter = nullptr;
	const FTransform Seat = SeatPoint->GetComponentTransform();
	Prisoner->LeaveSeat();
	ForceNetUpdate();
	if (RYRagdoll::IsActive(Prisoner))
	{
		return; // its own recovery puts the body back on its feet
	}

	// Before the bowl, else beside or behind it: where a standing body fits
	const UCapsuleComponent* Capsule = Prisoner->GetCapsuleComponent();
	const float Radius = Capsule ? Capsule->GetScaledCapsuleRadius() : 34.f;
	const float HalfHeight = Prisoner->GetDefaultHalfHeight();
	const double Ahead = HalfSize().X + Radius + 6.0, Aside = HalfSize().Y + Radius + 6.0;
	const FVector2D Spots[] = { { Ahead, 0.0 }, { Ahead, 30.0 }, { Ahead, -30.0 }, { Ahead + 40.0, 0.0 }, { 0.0, Aside }, { 0.0, -Aside }, { -Ahead - 15.0, 0.0 } };
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(OddStandUp), false, Prisoner);
	const FVector Chest = Seat.GetLocation() + FVector(0.0, 0.0, 112.0);
	for (const FVector2D& Spot : Spots)
	{
		const FVector At = Seat.TransformPosition(FVector(Spot.X, Spot.Y, HalfHeight));
		FHitResult Ground;
		if (!World->LineTraceSingleByChannel(Ground, At, At - FVector(0.0, 0.0, HalfHeight + 60.0), ECC_Pawn, Params) || Ground.bStartPenetrating || Ground.ImpactNormal.Z < 0.7)
		{
			continue;
		}
		const FVector Loc = Ground.ImpactPoint + FVector(0.0, 0.0, HalfHeight + 3.0);
		if (World->OverlapBlockingTestByChannel(Loc, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(Radius, HalfHeight), Params)
			|| World->LineTraceTestByObjectType(Chest, FVector(Loc.X, Loc.Y, Chest.Z), FCollisionObjectQueryParams(ECC_WorldStatic), Params))
		{
			continue;
		}
		if (Prisoner->TeleportTo(Loc, FRotator(0.f, Seat.Rotator().Yaw, 0.f), false, true))
		{
			Prisoner->ForceNetUpdate();
			return;
		}
	}
	// Walled in: up onto it
	Prisoner->TeleportTo(GetActorLocation() + FVector(0.0, 0.0, HalfSize().Z + HalfHeight + 5.0), FRotator(0.f, Seat.Rotator().Yaw, 0.f), false, true);
	Prisoner->ForceNetUpdate();
}
