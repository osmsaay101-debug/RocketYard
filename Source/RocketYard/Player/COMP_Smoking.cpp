#include "Player/COMP_Smoking.h"

#include "AIController.h"
#include "Activities/ClubStage.h"
#include "Activities/DormCanteen.h"
#include "Activities/SeatedGameTable.h"
#include "Activities/TableTea.h"
#include "Animation/AnimSequence.h"
#include "Blueprint/UserWidget.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/PackageName.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/COMP_Stamina.h"
#include "Player/RYFirstPersonHands.h"
#include "Player/RYHandPoses.h"
#include "Player/RYHandRig.h"
#include "Player/RYSmokeField.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileFX.h"
#include "TimerManager.h"
#include "UI/WBP_SmokeHud.h"

namespace SmokingLocal
{
	// ---- how long each thing keeps the hands busy (s); the clips of Tools/Blender/build_smoking_g126.py are as long
	constexpr float TakeOutSeconds = 1.0f;
	constexpr float LightSeconds = 1.5f;
	constexpr float BlowSeconds = 1.2f;
	constexpr float CoughSeconds = 1.4f;
	constexpr float FlickSeconds = 0.7f;
	constexpr float AshSeconds = 1.15f;
	constexpr float StubSeconds = 1.35f;
	/** By ERYSmokeFx */
	constexpr float Long[] = { 0.f, TakeOutSeconds, LightSeconds, BlowSeconds, BlowSeconds, CoughSeconds, FlickSeconds, AshSeconds, StubSeconds };
	/** He can draw again so soon after he let go */
	constexpr float NextDraw = 0.45f;
	/** The cigarette is out of the pack; the flame burns from .. to, and it has caught then; the butt leaves the fingers */
	constexpr float OutOfPack = 0.45f;
	constexpr float FlameFrom = 0.45f;
	constexpr float FlameTo = 1.15f;
	constexpr float Caught = 0.95f;
	constexpr float LetsGo = 0.3f;
	/** The smoke streams out from then on */
	constexpr float BlowFrom = 0.22f;

	// ---- G-174: at an ashtray (SM_Yard_Ashtray: its rim is 2.62 cm high, the ash in it 1 cm)
	/** The hand is over it; it taps twice; it goes back from then on */
	constexpr float TrayThere = 0.36f;
	constexpr float AshTaps[] = { 0.46f, 0.70f };
	constexpr float AshBack = 0.82f;
	/** Pressed onto the bottom; the fingers let go of it */
	constexpr float StubDown = 0.5f;
	constexpr float StubLetsGo = 0.95f;
	/** So much paper a stubbed one has at most, and how large it lies there */
	constexpr float StubShare = 0.2f;
	constexpr double StubScale = 0.65;
	/** With less paper than this it is the butt that flies */
	constexpr float ButtShare = 0.12f;
	/** Half as thick as SM_Cigarette is */
	constexpr float CigaretteRadius = 0.57f;
	/** What he throws or what another machine threw is not shown twice within so long */
	constexpr double AnswerSeconds = 2.0;
	/** The empty pack flies so long before the lighter is away */
	constexpr float PackThrown = LightSeconds - 0.14f;
	/** G-142: over a table it is a smaller cloud that is gone sooner, or nobody would see his cards */
	constexpr float TableCloud = 0.6f;

	// ---- SM_Cigarette: filter and paper along +Z (cm), the fingers hold it here
	constexpr double FilterLength = 4.8; // with the last bit of paper, which never burns
	constexpr double PaperLength = 6.4;
	constexpr double GripAt = 3.0;
	/** Where the flame stands on SM_Lighter */
	const FVector LighterFlameAt(0.0, -0.3, 4.65);

	const FName RightHand(TEXT("RightHand"));
	const FName LeftHand(TEXT("LeftHand"));
	const FName Head(TEXT("Head"));

	/** Null when it is not there yet: leaves a gap, not an error at every start */
	template <typename T>
	T* Load(const TCHAR* Path)
	{
		return FPackageName::DoesPackageExist(FPackageName::ObjectPathToPackageName(FString(Path))) ? LoadObject<T>(nullptr, Path) : nullptr;
	}
	#define RY_SMOKE_MESH(Name) SmokingLocal::Load<UStaticMesh>(TEXT("/Game/Art/Props/Smoking/" Name "." Name))
	#define RY_SMOKE_CLIP(Name) SmokingLocal::Load<UAnimSequence>(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_" Name ".Anim_Prisoner_V3_" Name))
	#define RY_SMOKE_SOUND(Name) SmokingLocal::Load<USoundBase>(TEXT("/Game/Audio/Canteen/" Name "." Name))

	void Tell(const APawn* Who, const FString& Text, ENotifySeverity Severity = ENotifySeverity::Info)
	{
		if (APC_PrisonerController* PC = Who ? Cast<APC_PrisonerController>(Who->GetController()) : nullptr)
		{
			PC->Client_ShowStatusMessage(FText::FromString(Text), Severity);
		}
	}

	/** A place in the view: where it is, which way its +Z and its front look (x forward, y right, z up) */
	FTransform InView(const FVector& At, const FVector& Axis, const FVector& Front)
	{
		return FTransform(FRotationMatrix::MakeFromZX(Axis, Front).ToQuat(), At);
	}

	float Ramp(float T, float From, float To)
	{
		return FMath::SmoothStep(From, To, T);
	}
}

UCOMP_Smoking::UCOMP_Smoking()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false; // only while there is something to see or to burn
	SetIsReplicatedByDefault(true);

	CigaretteMesh = RY_SMOKE_MESH("SM_Cigarette");
	ButtMesh = RY_SMOKE_MESH("SM_Cigarette_Butt");
	LighterMesh = RY_SMOKE_MESH("SM_Lighter");
	FlameMesh = RY_SMOKE_MESH("SM_Lighter_Flame");
	UAnimSequence* TakeOutClip = RY_SMOKE_CLIP("Smoke_TakeOut");
	UAnimSequence* FlickClip = RY_SMOKE_CLIP("Smoke_Flick");
	UAnimSequence* BlowClip = RY_SMOKE_CLIP("Smoke_Blow");
	UAnimSequence* PressClip = RY_SMOKE_CLIP("Press");
	Clips.Shots = { nullptr, TakeOutClip, RY_SMOKE_CLIP("Smoke_Light"), BlowClip, BlowClip, RY_SMOKE_CLIP("Smoke_Cough"), FlickClip, FlickClip, PressClip };
	Clips.Draw = RY_SMOKE_CLIP("Smoke_Draw");
	FRYSmokeClips& Zargana = BodyClips.Add(TEXT("SK_Zargana"));
	BlowClip = RY_SMOKE_CLIP("Smoke_Blow_Zargana");
	Zargana.Shots = { nullptr, TakeOutClip, RY_SMOKE_CLIP("Smoke_Light_Zargana"), BlowClip, BlowClip, RY_SMOKE_CLIP("Smoke_Cough_Zargana"), FlickClip, FlickClip, PressClip };
	Zargana.Draw = RY_SMOKE_CLIP("Smoke_Draw_Zargana");
	BodyClips.Add(TEXT("SK_Av_Body"), FRYSmokeClips(Zargana)); // G-161: the shared body's mouth is where Zargana's was
	SeatedReach = RY_SMOKE_CLIP("Sit_Okey_Play");
	for (double& Once : BeganHimself)
	{
		Once = -100.0;
	}

	PackSound = RY_SMOKE_SOUND("SFX_Smoke_Pack");
	LighterOpenSound = RY_SMOKE_SOUND("SFX_Lighter_Open");
	LighterStrikeSounds = { RY_SMOKE_SOUND("SFX_Lighter_Strike_01"), RY_SMOKE_SOUND("SFX_Lighter_Strike_02") };
	LighterCloseSound = RY_SMOKE_SOUND("SFX_Lighter_Close");
	DrawLoop = RY_SMOKE_SOUND("SFX_Smoke_Draw");
	BlowSounds = { RY_SMOKE_SOUND("SFX_Smoke_Blow_01"), RY_SMOKE_SOUND("SFX_Smoke_Blow_02") };
	CoughSounds = { RY_SMOKE_SOUND("SFX_Smoke_Cough_01"), RY_SMOKE_SOUND("SFX_Smoke_Cough_02"), RY_SMOKE_SOUND("SFX_Smoke_Cough_03") };
	FlickSound = RY_SMOKE_SOUND("SFX_Smoke_Flick");
	OutSound = RY_SMOKE_SOUND("SFX_Smoke_Out");
	CloseSounds = SmokingLocal::Load<USoundAttenuation>(TEXT("/Game/Audio/Club/ATT_Club_Close.ATT_Club_Close"));
}

void UCOMP_Smoking::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UCOMP_Smoking, State);
	DOREPLIFETIME_CONDITION(UCOMP_Smoking, Packs, COND_OwnerOnly);
	DOREPLIFETIME_CONDITION(UCOMP_Smoking, Brand, COND_OwnerOnly);
}

void UCOMP_Smoking::BeginPlay()
{
	Super::BeginPlay();
	Prisoner()->GetToolsComponent()->AddTickPrerequisiteComponent(this); // the own hands follow what is shown here in the same frame
	if (URYTactileFX::ShowsCosmetics(this))
	{
		GetWorld()->GetTimerManager().SetTimer(HudTimer, this, &UCOMP_Smoking::RefreshHud, 0.1f, true);
	}
}

void UCOMP_Smoking::EndPlay(const EEndPlayReason::Type Reason)
{
	if (const UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(HudTimer);
	}
	if (Hud)
	{
		Hud->RemoveFromParent();
		Hud = nullptr;
	}
	HideAll();
	Super::EndPlay(Reason);
}

ACH_Prisoner* UCOMP_Smoking::Prisoner() const
{
	return CastChecked<ACH_Prisoner>(GetOwner());
}

const FRYSmokeClips& UCOMP_Smoking::ClipsOf(const USkeletalMesh* Body) const
{
	const FRYSmokeClips* Its = Body ? BodyClips.Find(Body->GetFName()) : nullptr;
	return Its ? *Its : Clips;
}

bool UCOMP_Smoking::Smokes(const ACH_Prisoner* Prisoner)
{
	const UCOMP_Smoking* Mine = Prisoner ? Prisoner->GetSmokingComponent() : nullptr;
	return Mine && Mine->IsOut();
}

const FRYCanteenRow* UCOMP_Smoking::Row() const
{
	const uint8 Product = IsOut() ? State.Product : ShownProduct;
	const ADormCanteen* Canteen = Product != FRYSmokeState::NoProduct ? ADormCanteen::Get(this) : nullptr;
	return Canteen ? Canteen->RowOf(Product) : nullptr;
}

bool UCOMP_Smoking::CanSmoke() const
{
	const ACH_Prisoner* P = Prisoner();
	const UCharacterMovementComponent* Move = P->GetCharacterMovement();
	// At a game table his hands belong to the game, one of them has room for it all the same
	const bool bFree = AtTable() ? !P->IsTased() && !P->IsGettingUp() && !P->IsHandsUp() && !P->IsAdminSpectating() && !P->GetCarriedActor() && !P->GetHeldFloppingFish()
		: ADormCanteen::CanHold(P);
	return bFree && P->GetEquippedToolSlot() == 0 && !ADormCanteen::TreatOf(P) && !AClubStage::DrinkOf(P) && !(Move && Move->IsSwimming());
}

bool UCOMP_Smoking::AtTable() const
{
	return ASeatedGameTable::SatOn(Prisoner()) != nullptr;
}

bool UCOMP_Smoking::IsDrawing() const
{
	if (!IsLit() || !Prisoner()->IsLocallyControlled())
	{
		return IsLit() && State.bDrawing;
	}
	// He has let go: the server's answer is still under way
	const bool bLetGo = Act == ERYSmokeFx::Blow || Act == ERYSmokeFx::Ring;
	return bHeld || (State.bDrawing && !bLetGo);
}

int32 UCOMP_Smoking::CountInPocket() const
{
	int32 Sum = 0;
	for (const FRYPocketPack& P : Packs)
	{
		Sum += P.Count;
	}
	return Sum;
}

void UCOMP_Smoking::OnRep_State()
{
	// The cough came, but not the packet with its looks. Only an old draw: a new one may have begun meanwhile
	if (bWasDrawing && !State.bDrawing && Now() - HeldSince > 1.2)
	{
		bHeld = false;
	}
	bWasDrawing = State.bDrawing;
	if (IsOut())
	{
		ShownProduct = State.Product;
	}
	else
	{
		bHeld = false;
	}
	if (!State.bLit)
	{
		LetGoAt = -100.0; // the answer is here, or a new one is
	}
	Wake();
}

// =====================================================================================================================
// Server
// =====================================================================================================================

double UCOMP_Smoking::Now() const
{
	return GetWorld()->GetTimeSeconds();
}

void UCOMP_Smoking::Changed()
{
	State.Left = static_cast<uint8>(FMath::Clamp(FMath::CeilToInt32(PaperLeft * FRYSmokeState::Steps), 0, static_cast<int32>(FRYSmokeState::Steps)));
	GetOwner()->ForceNetUpdate();
	OnRep_State(); // the host's own screen
}

FRYPocketPack* UCOMP_Smoking::PackOf(FName InBrand)
{
	return Packs.FindByPredicate([InBrand](const FRYPocketPack& P) { return P.Brand == InBrand; });
}

bool UCOMP_Smoking::HasRoomFor(FName InBrand, int32 Count) const
{
	return Count <= RoomFor(InBrand);
}

int32 UCOMP_Smoking::RoomFor(FName InBrand) const
{
	const FRYPocketPack* Its = PackOf(InBrand);
	return FMath::Max(0, PocketRoom - (Its ? Its->Count : 0));
}

int32 UCOMP_Smoking::PackSizeOf(FName InBrand) const
{
	const ADormCanteen* Canteen = ADormCanteen::Get(this);
	const FRYCanteenRow* Its = Canteen ? Canteen->RowOf(Canteen->NumberOf(InBrand)) : nullptr;
	return Its && Its->Kind == ECanteenKind::Cigarette ? FMath::Max(1, Its->Uses) : 20;
}

FName UCOMP_Smoking::BrandInHand() const
{
	const ADormCanteen* Canteen = IsOut() ? ADormCanteen::Get(this) : nullptr;
	return Canteen ? Canteen->NameOf(State.Product) : NAME_None;
}

bool UCOMP_Smoking::GetOpenPack(int32& OutLeft, int32& OutSize, int32& OutMore) const
{
	const FName InHand = BrandInHand();
	const FRYPocketPack* Its = PackOf(InHand.IsNone() ? Brand : InHand);
	if (!Its && InHand.IsNone() && Packs.Num() > 0)
	{
		Its = &Packs[0]; // as TakeOut does it
	}
	const FName Which = Its ? Its->Brand : InHand;
	OutSize = Its && Its->PackSize > 0 ? Its->PackSize : PackSizeOf(Which);
	OutLeft = LeftInPack(Its ? Its->Count : 0, OutSize);
	OutMore = Its ? (Its->Count - 1) / OutSize : 0;
	return !Which.IsNone();
}

FString UCOMP_Smoking::GetPackText() const
{
	int32 Left = 0, Size = 0, More = 0;
	return GetOpenPack(Left, Size, More) ? FString::Printf(TEXT("%d/%d"), Left, Size) : FString();
}

bool UCOMP_Smoking::IsLastOfPack() const
{
	const FRYPocketPack* Its = PackOf(BrandInHand());
	return Its && LeftInPack(Its->Count, Its->PackSize) == 1;
}

bool UCOMP_Smoking::ServerAdd(FName InBrand, int32 Count)
{
	if (!GetOwner()->HasAuthority() || InBrand.IsNone() || Count <= 0 || !HasRoomFor(InBrand, Count))
	{
		return false;
	}
	FRYPocketPack* Mine = PackOf(InBrand);
	if (!Mine)
	{
		Mine = &Packs.AddDefaulted_GetRef();
		Mine->Brand = InBrand;
	}
	Mine->Count += Count;
	Mine->PackSize = PackSizeOf(InBrand);
	Brand = InBrand; // the new ones first
	return true;
}

void UCOMP_Smoking::RestorePacks(const TArray<FRYPocketPack>& Saved)
{
	Packs.Reset();
	for (const FRYPocketPack& P : Saved)
	{
		// G-174: a pack held four or five when this was saved: whatever was left of them is a full one of today
		const int32 Count = P.PackSize > 0 || P.Count <= 0 ? P.Count : PackSizeOf(P.Brand);
		ServerAdd(P.Brand, FMath::Clamp(Count, 0, PocketRoom));
	}
}

void UCOMP_Smoking::Server_Wish_Implementation(ERYSmokeWish Wish)
{
	// Who: the owner of this component, and only what is in his own pocket and hand. How far: nowhere. How often: one wish per
	// WishCooldown and none while his hands are busy with the one before; letting go of the button always counts, once per draw.
	if (State.bDrawing && (Wish == ERYSmokeWish::DrawOff || Wish == ERYSmokeWish::Ring))
	{
		EndDraw(Wish == ERYSmokeWish::Ring);
		return;
	}
	if (Wish == ERYSmokeWish::Flick)
	{
		// G-174: at any moment, also in the middle of a draw. How often: once per cigarette, then it is not lit any more
		if (IsLit())
		{
			Flick();
		}
		return;
	}
	const double T = Now();
	constexpr double Early = 0.15; // his own machine began a little before; a wish that comes early by the network's jitter counts
	if (T < NextWish || T < BusyUntil - Early || State.bDrawing || FlickAt > 0.0)
	{
		return;
	}
	NextWish = T + WishCooldown;
	switch (Wish)
	{
	case ERYSmokeWish::Key:
		if (!IsOut())
		{
			TakeOut();
			bLightNext = IsOut() && AtTable();
			if (bLightNext && !bToldAtTable)
			{
				bToldAtTable = true;
				SmokingLocal::Tell(Prisoner(), TEXT("[7] Basılı tut: içine çek, bırak: üfle"));
			}
		}
		else if (AtTable())
		{
			break; // there the key lights it and draws on it
		}
		else if (State.bLit)
		{
			Flick();
		}
		else
		{
			PutBack();
		}
		break;
	case ERYSmokeWish::Light:
		if (IsOut() && !State.bLit && CanSmoke())
		{
			Light();
		}
		break;
	case ERYSmokeWish::DrawOn:
		if (IsLit() && CanSmoke())
		{
			State.bDrawing = true;
			DrawnSince = T;
			Changed();
		}
		break;
	case ERYSmokeWish::NextBrand:
		if (IsOut() && !State.bLit && Packs.Num() > 0)
		{
			const ADormCanteen* Canteen = ADormCanteen::Get(this);
			const FName InHand = Canteen ? Canteen->NameOf(State.Product) : NAME_None;
			const int32 At = Packs.IndexOfByPredicate([InHand](const FRYPocketPack& P) { return P.Brand == InHand; });
			const FName Next = Packs[(At + 1) % Packs.Num()].Brand; // his own pack may be empty and gone: then it is the first one
			if (Next != InHand)
			{
				PutBack();
				Brand = Next;
				TakeOut();
			}
		}
		break;
	case ERYSmokeWish::Ash:
	case ERYSmokeWish::Stub:
		// How far: the ashtray of the table he sits at, or one that the server finds beside the body it has for him
		if (FTransform There; IsLit() && CanSmoke() && ATableTea::FindAshtray(Prisoner(), There))
		{
			if (Wish == ERYSmokeWish::Stub)
			{
				LoseIt(ERYSmokeFx::Stub, SmokingLocal::StubSeconds);
				break;
			}
			BusyUntil = T + SmokingLocal::AshSeconds;
			Multicast_Fx(ERYSmokeFx::Ash, 0);
		}
		break;
	default:
		break;
	}
}

void UCOMP_Smoking::Server_SipTea_Implementation()
{
	// Who, how far, how often: ATableTea::ServerSip. It only finds the table whose stool the owner of this component sits on
	if (ATableTea* Tea = ATableTea::Of(ASeatedGameTable::SatOn(Prisoner())))
	{
		Tea->ServerSip(Prisoner());
	}
}

void UCOMP_Smoking::TakeOut()
{
	ACH_Prisoner* P = Prisoner();
	const ADormCanteen* Canteen = ADormCanteen::Get(this);
	if (Packs.Num() == 0)
	{
		SmokingLocal::Tell(P, TEXT("Sigaran yok. Koğuş kantininde satılıyor."));
		return;
	}
	if (!Canteen)
	{
		return; // a test map without it
	}
	FRYPocketPack* From = PackOf(Brand);
	if (!From)
	{
		From = &Packs[0];
	}
	const int32 Product = Canteen->NumberOf(From->Brand);
	if (Product == INDEX_NONE)
	{
		Packs.RemoveAt(static_cast<int32>(From - Packs.GetData())); // an old save's brand that is not sold any more
		return;
	}
	if (P->GetEquippedToolSlot() != 0)
	{
		P->GetToolsComponent()->Server_EquipToolSlot(0);
	}
	if (!CanSmoke())
	{
		SmokingLocal::Tell(P, TEXT("Önce ellerini boşalt."));
		return;
	}
	Brand = From->Brand; // it still counts to the pack until it is lit (SpendOne)
	State = FRYSmokeState();
	State.Product = static_cast<uint8>(Product);
	PaperLeft = 1.f;
	LitAt = FlickAt = 0.0;
	BusyUntil = Now() + SmokingLocal::TakeOutSeconds;
	Changed();
	Multicast_Fx(ERYSmokeFx::TakeOut, 0);
}

void UCOMP_Smoking::Light()
{
	bLightNext = false;
	LitAt = Now() + SmokingLocal::Caught;
	BusyUntil = Now() + SmokingLocal::LightSeconds;
	Multicast_Fx(ERYSmokeFx::Light, IsLastOfPack() ? 255 : 0);
}

void UCOMP_Smoking::SpendOne()
{
	const FName InHand = BrandInHand();
	FRYPocketPack* Its = PackOf(InHand);
	if (!Its)
	{
		return;
	}
	const bool bLast = IsLastOfPack();
	const int32 Rest = --Its->Count;
	if (Rest <= 0)
	{
		Packs.RemoveAll([InHand](const FRYPocketPack& Old) { return Old.Brand == InHand; });
	}
	if (bLast)
	{
		SmokingLocal::Tell(Prisoner(), Rest > 0 ? TEXT("Paket bitti, yenisini açtın.") : TEXT("Paketin son sigarası. Yenisi koğuş kantininde."));
	}
}

void UCOMP_Smoking::PutBack()
{
	bLightNext = false;
	State.Product = FRYSmokeState::NoProduct; // it never left the count
	State.bDrawing = false;
	LitAt = 0.0;
	Changed();
}

void UCOMP_Smoking::EndDraw(bool bRing)
{
	const FRYCanteenRow* R = Row();
	const float Drawn = static_cast<float>(Now() - DrawnSince);
	const float Amount = FMath::Clamp(Drawn / FMath::Max(0.5f, R ? R->HarshSeconds : 2.f), 0.12f, 1.f);
	State.bDrawing = false;
	BusyUntil = Now() + SmokingLocal::NextDraw;
	Changed();
	Multicast_Fx(bRing && Drawn >= RingDraw - 0.15f ? ERYSmokeFx::Ring : ERYSmokeFx::Blow, static_cast<uint8>(FMath::RoundToInt32(Amount * 255.f)));
}

void UCOMP_Smoking::Cough()
{
	State.bDrawing = false;
	BusyUntil = Now() + SmokingLocal::CoughSeconds;
	Prisoner()->GetStaminaComponent()->DrainStamina(CoughEnergy);
	Changed();
	Multicast_Fx(ERYSmokeFx::Cough, 255);
}

void UCOMP_Smoking::Flick()
{
	LoseIt(ERYSmokeFx::Flick, SmokingLocal::FlickSeconds);
}

void UCOMP_Smoking::LoseIt(ERYSmokeFx Fx, float Seconds)
{
	State.Product = FRYSmokeState::NoProduct;
	State.bDrawing = State.bLit = false;
	FlickAt = LitAt = 0.0;
	BusyUntil = Now() + Seconds;
	Changed();
	Multicast_Fx(Fx, 0);
}

void UCOMP_Smoking::ServerFreeHand()
{
	if (GetOwner()->HasAuthority() && IsOut())
	{
		State.bLit ? Flick() : PutBack();
	}
}

bool UCOMP_Smoking::ServerDrop()
{
	if (!GetOwner()->HasAuthority() || !IsOut())
	{
		return false;
	}
	if (State.bLit)
	{
		Flick();
		return true;
	}
	ADormCanteen* Canteen = ADormCanteen::Get(this);
	const FName InHand = BrandInHand();
	const FRYPocketPack* Its = PackOf(InHand);
	if (!Canteen || !Its || !Canteen->ServerLayDown(Prisoner(), State.Product, Its->Count))
	{
		return false;
	}
	Packs.RemoveAll([InHand](const FRYPocketPack& Old) { return Old.Brand == InHand; });
	State.Product = FRYSmokeState::NoProduct;
	LitAt = 0.0;
	Changed();
	return true;
}

void UCOMP_Smoking::ServerTick(float DeltaTime)
{
	if (!IsOut())
	{
		return;
	}
	if (!CanSmoke())
	{
		// Knocked down, a tool in the hand, a crate, the sea: the burning one falls, the other one is quickly put away
		State.bLit ? Flick() : PutBack();
		return;
	}
	const double T = Now();
	if (LitAt > 0.0 && T >= LitAt)
	{
		LitAt = 0.0;
		SpendOne();
		State.bLit = true;
		Changed();
	}
	if (!State.bLit)
	{
		if (bLightNext && T >= BusyUntil)
		{
			Light();
		}
		return;
	}
	const FRYCanteenRow* R = Row();
	PaperLeft = FMath::Max(0.f, PaperLeft - DeltaTime * (State.bDrawing ? DrawBurnScale : 1.f) / FMath::Max(5.f, R ? R->BurnSeconds : 80.f));
	State.Left = static_cast<uint8>(FMath::CeilToInt32(PaperLeft * FRYSmokeState::Steps));
	if (State.bDrawing && T - DrawnSince > FMath::Max(0.5f, R ? R->HarshSeconds : 2.f) * 1.12f)
	{
		Cough();
	}
	if (PaperLeft <= 0.f && FlickAt <= 0.0)
	{
		if (State.bDrawing)
		{
			EndDraw(false);
		}
		FlickAt = FMath::Max(T, BusyUntil) + 0.5;
	}
	if (FlickAt > 0.0 && T >= FlickAt)
	{
		Flick();
	}
}

// =====================================================================================================================
// The player's own machine
// =====================================================================================================================

bool UCOMP_Smoking::KeysAreHis() const
{
	const APlayerController* PC = Cast<APlayerController>(Prisoner()->GetController());
	return PC && !PC->bShowMouseCursor && !Prisoner()->IsTased() && !Prisoner()->IsAdminSpectating();
}

void UCOMP_Smoking::HandleKey()
{
	if (KeysAreHis())
	{
		if (IsOut() && AtTable())
		{
			HandlePress(); // G-142: the mouse plays
			bKeyHeld = bHeld;
			return;
		}
		if (!HandleFlickKey())
		{
			Server_Wish(ERYSmokeWish::Key);
		}
	}
}

void UCOMP_Smoking::WishAtOnce(ERYSmokeWish Wish, ERYSmokeFx Fx)
{
	BeganHimself[static_cast<int32>(Fx)] = Now();
	Begin(Fx, 0.f);
	Server_Wish(Wish);
}

bool UCOMP_Smoking::HandleFlickKey()
{
	if (!IsOut() || !KeysAreHis() || Now() - LetGoAt < SmokingLocal::AnswerSeconds)
	{
		return false;
	}
	if (Act == ERYSmokeFx::Light || Act == ERYSmokeFx::Flick || Act == ERYSmokeFx::Stub)
	{
		return true; // it is just catching fire, or it is on its way already
	}
	if (!State.bLit)
	{
		return false; // that puts it back into the pack, or lays the pack down
	}
	bKeyHeld = false;
	AshKeySince = -1.0;
	WishAtOnce(ERYSmokeWish::Flick, ERYSmokeFx::Flick);
	return true;
}

bool UCOMP_Smoking::SeesAshtray() const
{
	const ACH_Prisoner* P = Prisoner();
	FTransform There;
	if (!ATableTea::FindAshtray(P, There))
	{
		return false;
	}
	// On his feet he looks roughly there; the server measures how far it is
	return AtTable() || ((There.GetLocation() - P->GetPawnViewLocation()).GetSafeNormal() | P->GetControlRotation().Vector()) > 0.6;
}

void UCOMP_Smoking::WishAtTray(ERYSmokeWish Wish, ERYSmokeFx Fx)
{
	if (IsLit() && !bHeld && !State.bDrawing && Now() >= LocalBusyUntil && Now() - LetGoAt > SmokingLocal::AnswerSeconds && KeysAreHis() && CanSmoke() && SeesAshtray())
	{
		WishAtOnce(Wish, Fx);
	}
}

void UCOMP_Smoking::HandleAshKey()
{
	AshKeySince = IsLit() && KeysAreHis() ? Now() : -1.0; // TickComponent sees when it has been held long enough
}

void UCOMP_Smoking::HandleAshKeyRelease()
{
	const bool bShort = AshKeySince >= 0.0;
	AshKeySince = -1.0;
	if (bShort)
	{
		WishAtTray(ERYSmokeWish::Ash, ERYSmokeFx::Ash);
	}
}

void UCOMP_Smoking::HandleTeaKey()
{
	// The glass goes to the lips: not while the cigarette is there
	if (KeysAreHis() && !bHeld && Act != ERYSmokeFx::Light && ATableTea::CanSip(Prisoner()))
	{
		Server_SipTea();
	}
}

void UCOMP_Smoking::Debug_Key(const FString& Key, bool bDown)
{
	if (Key == TEXT("7"))
	{
		bDown ? HandleKey() : HandleKeyRelease();
	}
	else if (Key == TEXT("R"))
	{
		bDown ? HandleAshKey() : HandleAshKeyRelease();
	}
	else if (Key == TEXT("Q") && bDown)
	{
		HandleFlickKey();
	}
	else if (Key == TEXT("LMB"))
	{
		bDown ? static_cast<void>(HandlePress()) : HandleRelease();
	}
	else if (Key == TEXT("X") && bDown)
	{
		HandleTeaKey();
	}
}

FString UCOMP_Smoking::Debug_Why() const
{
	const ACH_Prisoner* P = Prisoner();
	const UCharacterMovementComponent* Move = P->GetCharacterMovement();
	return FString::Printf(TEXT("act %d keys %d can %d (slot %d hold %d table %d tased %d up %d hands %d carries %d fish %d treat %d drink %d swims %d) held %d draws %d busy %.2f letgo %.2f tray %d"),
		static_cast<int32>(Act), KeysAreHis(), CanSmoke(), P->GetEquippedToolSlot(), ADormCanteen::CanHold(P), AtTable(), P->IsTased(), P->IsGettingUp(), P->IsHandsUp(), P->GetCarriedActor() != nullptr,
		P->GetHeldFloppingFish() != nullptr, ADormCanteen::TreatOf(P) != nullptr, AClubStage::DrinkOf(P) != nullptr, Move && Move->IsSwimming(), bHeld, State.bDrawing,
		LocalBusyUntil - Now(), Now() - LetGoAt, SeesAshtray());
}

FString UCOMP_Smoking::Debug_State() const
{
	return FString::Printf(TEXT("%d %d %s"), static_cast<int32>(State.Product), State.bLit ? 1 : 0, *GetPackText());
}

void UCOMP_Smoking::HandleKeyRelease()
{
	if (bKeyHeld)
	{
		Release();
	}
}

bool UCOMP_Smoking::HandlePress()
{
	if (!IsOut())
	{
		return false;
	}
	const double T = Now();
	if (bHeld || T < LocalBusyUntil || !CanSmoke())
	{
		return true;
	}
	if (!State.bLit)
	{
		Begin(ERYSmokeFx::Light, IsLastOfPack() ? 1.f : 0.f); // at once on his own screen
		Server_Wish(ERYSmokeWish::Light);
	}
	else if (State.Left > 0 && T - LetGoAt > SmokingLocal::AnswerSeconds)
	{
		bHeld = true;
		HeldSince = T;
		++TimesDrawn;
		Server_Wish(ERYSmokeWish::DrawOn);
	}
	return true;
}

void UCOMP_Smoking::HandleRelease()
{
	if (!bKeyHeld) // that click was a card
	{
		Release();
	}
}

void UCOMP_Smoking::Release()
{
	bKeyHeld = false;
	if (bHeld)
	{
		bHeld = false;
		const FRYCanteenRow* R = Row();
		Begin(ERYSmokeFx::Blow, FMath::Clamp(static_cast<float>(Now() - HeldSince) / FMath::Max(0.5f, R ? R->HarshSeconds : 2.f), 0.12f, 1.f));
		Server_Wish(ERYSmokeWish::DrawOff);
	}
}

bool UCOMP_Smoking::HandleAltPress()
{
	if (!IsOut())
	{
		return false;
	}
	if (bHeld && Now() - HeldSince >= RingDraw)
	{
		bHeld = false;
		Begin(ERYSmokeFx::Ring, 1.f);
		Server_Wish(ERYSmokeWish::Ring);
	}
	else if (!State.bLit && Now() >= LocalBusyUntil)
	{
		Server_Wish(ERYSmokeWish::NextBrand);
	}
	return true;
}

FText UCOMP_Smoking::GetPrompt() const
{
	const FRYCanteenRow* R = IsOut() ? Row() : nullptr;
	if (!R || !CanSmoke() || Act == ERYSmokeFx::TakeOut || Act == ERYSmokeFx::Light)
	{
		return FText::GetEmpty();
	}
	if (State.bLit)
	{
		// He is told twice, then the view is free
		return TimesDrawn < 2 ? FText::FromString(TEXT("[Sol Tık] Basılı tut: içine çek, bırak: üfle")) : FText::GetEmpty();
	}
	const FString Others = Packs.Num() > 1 ? TEXT("   -   [Sağ Tık] Başka marka") : TEXT("");
	return FText::FromString(FString::Printf(TEXT("[Sol Tık] %s Yak%s"), *R->DisplayName.ToString(), *Others));
}

bool UCOMP_Smoking::GetHud(FRYSmokeHud& Out) const
{
	Out = FRYSmokeHud();
	if (!KeysAreHis())
	{
		return false; // a window is open
	}
	Out.bAtTable = AtTable();
	const bool bHas = GetOpenPack(Out.Left, Out.Size, Out.More);
	const bool bSmokes = IsOut() && Now() - LetGoAt > SmokingLocal::AnswerSeconds;
	Out.bCounts = bSmokes || (Out.bAtTable && bHas);
	if (bSmokes && State.bLit)
	{
		Out.Say(TEXT("Q"), TEXT("Fırlat"));
		if (SeesAshtray())
		{
			Out.Say(TEXT("R"), TEXT("Kül dök, basılı tut: söndür"));
		}
	}
	else if (Out.bAtTable && !bSmokes && bHas)
	{
		Out.Say(TEXT("7"), TEXT("Sigara yak"));
	}
	if (const int32 Sips = Out.bAtTable ? ATableTea::SipsBefore(Prisoner()) : INDEX_NONE; Sips != INDEX_NONE)
	{
		Sips > 0 ? Out.Say(TEXT("X"), *(ATableTea::NameBefore(Prisoner()) + TEXT(" iç"))) : Out.Say(TEXT("F"), TEXT("Kalk, boş bardağı alıp kantinde doldur"));
	}
	return Out.bCounts || Out.Lines.Num() > 0;
}

void UCOMP_Smoking::RefreshHud()
{
	const ACH_Prisoner* P = Prisoner();
	APlayerController* PC = P->IsLocallyControlled() ? Cast<APlayerController>(P->GetController()) : nullptr;
	FRYSmokeHud Says;
	const bool bShown = PC && PC->GetLocalPlayer() && GetHud(Says);
	if (bShown && !Hud)
	{
		Hud = CreateWidget<UWBP_SmokeHud>(PC, UWBP_SmokeHud::StaticClass());
		if (Hud)
		{
			Hud->AddToViewport(-2); // below the HUD (0) and the one of the stations (-1)
		}
	}
	if (Hud)
	{
		Hud->Show(bShown ? &Says : nullptr);
	}
}

// =====================================================================================================================
// Looks and sounds
// =====================================================================================================================

void UCOMP_Smoking::Multicast_Fx_Implementation(ERYSmokeFx Fx, uint8 Amount)
{
	const bool bForeseen = Fx == ERYSmokeFx::Light || Fx == ERYSmokeFx::Blow || Fx == ERYSmokeFx::Ring;
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	if (bForeseen && Prisoner()->IsLocallyControlled() && Act == Fx && ActAge < 0.8f)
	{
		return; // his own screen has not waited for it
	}
	if (double& Once = BeganHimself[static_cast<int32>(Fx)]; Now() - Once < SmokingLocal::AnswerSeconds)
	{
		Once = -100.0; // G-174: neither for this
		return;
	}
	Begin(Fx, Amount / 255.f);
}

USoundBase* UCOMP_Smoking::AnyOf(const TArray<TObjectPtr<USoundBase>>& Sounds) const
{
	return Sounds.Num() > 0 ? Sounds[FMath::RandHelper(Sounds.Num())].Get() : nullptr;
}

void UCOMP_Smoking::PlayAtMouth(USoundBase* Sound, float Volume) const
{
	if (Sound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, Sound, Prisoner()->GetPawnViewLocation() - FVector(0.0, 0.0, 10.0), FRotator::ZeroRotator, Volume, FMath::FRandRange(0.95f, 1.05f), 0.f, CloseSounds);
	}
}

void UCOMP_Smoking::Begin(ERYSmokeFx Fx, float Amount)
{
	Act = Fx;
	ActAge = 0.f;
	ActAmount = Amount;
	ActStep = 0;
	PuffDebt = 0.f;
	const bool bAtTray = Fx == ERYSmokeFx::Ash || Fx == ERYSmokeFx::Stub;
	if (Fx == ERYSmokeFx::Cough || Fx == ERYSmokeFx::Flick || bAtTray)
	{
		bHeld = false; // the server ended the draw
	}
	bPackEmpty = Fx == ERYSmokeFx::Light && Amount > 0.5f;
	bTrayKnown = bAtTray && ATableTea::FindAshtray(Prisoner(), Tray);
	if (Fx == ERYSmokeFx::TakeOut)
	{
		PackClock = 0.f;
		LetGoAt = -100.0;
	}
	LocalBusyUntil = Now() + (Fx == ERYSmokeFx::Blow || Fx == ERYSmokeFx::Ring ? SmokingLocal::NextDraw : SmokingLocal::Long[static_cast<int32>(Fx)]);
	const USkeletalMeshComponent* Body = Prisoner()->GetMesh();
	const TArray<TObjectPtr<UAnimSequence>>& Shots = ClipsOf(Body ? Body->GetSkeletalMeshAsset() : nullptr).Shots;
	const bool bToTable = AtTable() && (Fx == ERYSmokeFx::Blow || Fx == ERYSmokeFx::Ring); // the hand goes back onto the table; the clip would end it below the top
	UAnimSequence* Clip = !bToTable && Shots.IsValidIndex(static_cast<int32>(Fx)) ? Shots[static_cast<int32>(Fx)].Get() : nullptr;
	Prisoner()->PlayOneShot(bAtTray && AtTable() ? SeatedReach.Get() : Clip);
	switch (Fx)
	{
	case ERYSmokeFx::TakeOut:
		PlayAtMouth(PackSound, 0.8f);
		break;
	case ERYSmokeFx::Light:
		PlayAtMouth(LighterOpenSound, 0.8f);
		break;
	case ERYSmokeFx::Blow:
	case ERYSmokeFx::Ring:
		PlayAtMouth(AnyOf(BlowSounds), 0.35f + 0.5f * Amount);
		break;
	case ERYSmokeFx::Cough:
		CoughBursts = 1 + FMath::RandHelper(FMath::Max(1, CoughSounds.Num())); // the sounds are of one, two and three coughs
		PlayAtMouth(CoughSounds.IsValidIndex(CoughBursts - 1) ? CoughSounds[CoughBursts - 1].Get() : nullptr);
		break;
	default:
		break;
	}
	Wake();
}

FString UCOMP_Smoking::Debug_Picture(USkeletalMesh* Look, int32 Product, ERYSmokeFx Fx, float Drawn, float Seconds, float Left, bool bLit, bool bOwnView, float Pitch, FVector SeenFrom)
{
	ACH_Prisoner* P = Prisoner();
	UWorld* World = GetWorld();
	if (!P || !World || World->IsGameWorld() || !P->FirstPersonCamera || !P->FirstPersonHands)
	{
		return FString();
	}
	USkeletalMeshComponent* Body = P->GetMesh();
	const FRotator Aim(Pitch, P->GetActorRotation().Yaw, 0.f);
	P->GetToolsComponent()->Debug_Equip(0); // he smokes with empty hands
	if (bOwnView)
	{
		if (!P->Controller)
		{
			P->Controller = World->SpawnActor<AAIController>(); // not possessed: only the view is needed
			P->Controller->SetFlags(RF_Transient);
		}
		P->Controller->SetControlRotation(Aim);
		P->FirstPersonHands->SetHandMesh(Look);
		FTransform Eye;
		const USceneComponent* Parent = EyeParent(Eye);
		SeenFrom = (Eye * Parent->GetComponentTransform()).GetLocation();
	}
	else
	{
		P->SetRemoteViewPitch(Pitch);
	}
	GFrameCounter = FMath::Max<uint64>(GFrameCounter, 1); // stands at 0 in a commandlet: the hands would take it for "never"
	State.Product = static_cast<uint8>(Product);
	State.Left = static_cast<uint8>(FMath::RoundToInt(Left * FRYSmokeState::Steps));
	State.bLit = bLit;
	ShownLeft = Left;
	ShownProduct = State.Product;
	ARYSmokeField* Field = ARYSmokeField::Get(this);
	constexpr float Dt = 1.f / 60.f;
	auto Step = [&]()
	{
		if (!bOwnView)
		{
			Body->TickAnimation(Dt, false);
			Body->RefreshBoneTransforms();
		}
		ShowTick(Dt);
		if (bOwnView)
		{
			P->UpdateCrouchCamera(Dt);
			P->GetToolsComponent()->TickComponent(Dt, LEVELTICK_All, nullptr);
		}
		if (Field)
		{
			Field->Debug_Step(Dt, SeenFrom);
		}
	};
	for (float T = 0.f; T < 0.6f; T += Dt)
	{
		Step(); // the arm comes up
	}
	State.bDrawing = Drawn > 0.f;
	for (float T = 0.f; T < Drawn; T += Dt)
	{
		Step();
	}
	const bool bStaysAtMouth = Fx == ERYSmokeFx::None && Drawn > 0.f;
	State.bDrawing = bStaysAtMouth;
	if (Fx != ERYSmokeFx::None)
	{
		Begin(Fx, FMath::Clamp(Drawn / 2.f, 0.1f, 1.f));
	}
	for (float T = 0.f; T < Seconds; T += Dt)
	{
		Step();
	}
	if (bOwnView)
	{
		P->FirstPersonCamera->SetWorldRotation(Aim);
		P->FirstPersonHands->SetOnlyOwnerSee(false);
	}
	auto Where = [&](const UStaticMeshComponent* C)
	{
		return C && C->IsVisible() ? P->GetActorTransform().InverseTransformPosition(C->GetComponentLocation()).ToCompactString() : FString(TEXT("-"));
	};
	return FString::Printf(TEXT("act %d %.2f mouth %.2f cigarette %s lighter %s flame %s pack %s head %s"), static_cast<int32>(Act), ActAge, Mouth, *Where(Cigarette), *Where(Lighter), *Where(Flame), *Where(Pack),
		*P->GetActorTransform().InverseTransformPosition(Body->GetSocketLocation(SmokingLocal::Head)).ToCompactString());
}

bool UCOMP_Smoking::WasOnScreen() const
{
	if (!GetWorld()->IsGameWorld())
	{
		return true; // Debug_Picture
	}
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	const FVector Eye = PC && PC->PlayerCameraManager ? PC->PlayerCameraManager->GetCameraLocation() : FVector::ZeroVector;
	return FVector::DistSquared(Eye, GetOwner()->GetActorLocation()) < FMath::Square(2500.0) && (Prisoner()->IsLocallyControlled() || GetOwner()->WasRecentlyRendered(0.5f));
}

void UCOMP_Smoking::HideAll()
{
	if (PackNumber)
	{
		PackNumber->DestroyComponent();
		PackNumber = nullptr;
	}
	for (TObjectPtr<UStaticMeshComponent>* C : { &PackLabel, &Cigarette, &Lighter, &Flame, &Pack })
	{
		if (*C)
		{
			(*C)->DestroyComponent();
			*C = nullptr;
		}
	}
	if (DrawSound)
	{
		DrawSound->DestroyComponent();
		DrawSound = nullptr;
		bDrawSounds = false;
	}
}

void UCOMP_Smoking::Hang(TObjectPtr<UStaticMeshComponent>& Thing, UStaticMesh* Mesh, bool bShown, bool bOwnView, FName Bone, const FTransform& InView, const FTransform& InHand)
{
	ACH_Prisoner* P = Prisoner();
	FTransform Eye;
	USceneComponent* Parent = bOwnView ? EyeParent(Eye) : P->GetMesh();
	if (!bShown || !Mesh || !Parent)
	{
		if (Thing)
		{
			Thing->SetVisibility(false);
		}
		return;
	}
	if (!Thing)
	{
		Thing = NewObject<UStaticMeshComponent>(P);
		Thing->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Thing->SetCastShadow(false);
		Thing->SetCanEverAffectNavigation(false);
		Thing->SetUsingAbsoluteScale(true); // the bones have a scale of 100
		Thing->SetCullDistance(4000.f);
		Thing->RegisterComponent();
	}
	if (Thing->GetStaticMesh() != Mesh)
	{
		Thing->SetStaticMesh(Mesh);
	}
	const FName Socket = bOwnView ? NAME_None : Bone;
	if (Thing->GetAttachParent() != Parent || Thing->GetAttachSocketName() != Socket)
	{
		Thing->AttachToComponent(Parent, FAttachmentTransformRules::KeepWorldTransform, Socket);
	}
	const FTransform Place = bOwnView ? InView * Eye : InHand;
	Thing->SetRelativeLocationAndRotation(Place.GetLocation(), Place.GetRotation());
	Thing->SetVisibility(true);
}

USceneComponent* UCOMP_Smoking::EyeParent(FTransform& OutEye) const
{
	const ACH_Prisoner* P = Prisoner();
	if (const ASeatedGameTable* Table = ASeatedGameTable::SatOn(P))
	{
		OutEye = FTransform(Table->GetSeatLook(P), Table->GetSeatEye());
		return P->GetSeat();
	}
	OutEye = FTransform::Identity;
	return P->FirstPersonCamera;
}

void UCOMP_Smoking::MouthNow(bool bOwnView, FVector& OutAt, FVector& OutWay) const
{
	const ACH_Prisoner* P = Prisoner();
	const FVector Aim = P->GetBaseAimRotation().Vector();
	const bool bTable = AtTable();
	if (bTable)
	{
		OutWay = (P->GetSeat()->GetForwardVector() + FVector(0.0, 0.0, 0.5)).GetSafeNormal(); // over the heads of the others, not onto their cards
	}
	else
	{
		OutWay = (FVector(Aim.X, Aim.Y, FMath::Clamp(Aim.Z, -0.35, 0.6)) + FVector(0.0, 0.0, 0.06)).GetSafeNormal();
	}
	if (bOwnView)
	{
		FTransform Eye;
		const USceneComponent* Parent = EyeParent(Eye);
		Eye = Eye * Parent->GetComponentTransform();
		OutWay = bTable ? OutWay : Eye.TransformVectorNoScale(FVector(1.0, 0.0, -0.04)).GetSafeNormal();
		OutAt = Eye.TransformPositionNoScale(FVector(17.0, 0.5, -8.5));
		return;
	}
	const USkeletalMeshComponent* Body = P->GetMesh();
	OutAt = bLipsKnown && Body ? Body->GetSocketTransform(SmokingLocal::Head).TransformPosition(LipsInHead) : P->GetPawnViewLocation() + Aim * 16.0 - FVector(0.0, 0.0, 8.0);
	OutAt += OutWay * 3.0;
}

void UCOMP_Smoking::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	if (GetOwner()->HasAuthority())
	{
		ServerTick(DeltaTime);
	}
	if (AshKeySince >= 0.0 && Now() - AshKeySince >= StubHold)
	{
		AshKeySince = -1.0;
		WishAtTray(ERYSmokeWish::Stub, ERYSmokeFx::Stub);
	}
	const bool bShows = URYTactileFX::ShowsCosmetics(this);
	if (bShows)
	{
		ShowTick(DeltaTime);
	}
	if (!IsOut() && (!bShows || (Act == ERYSmokeFx::None && Mouth < 0.01f && PackUp <= 0.f)))
	{
		HideAll();
		ShownProduct = FRYSmokeState::NoProduct;
		SetComponentTickEnabled(false);
	}
}

void UCOMP_Smoking::ShowTick(float DeltaTime)
{
	using namespace SmokingLocal;
	ACH_Prisoner* P = Prisoner();
	const FRYCanteenRow* R = Row();
	const bool bOwnView = P->IsLocallyControlled() && !P->IsThirdPerson();
	const bool bAtTable = AtTable(), bLips = bOwnView && bAtTable; // G-142: no hands, only the cigarette
	const FLinearColor Tint = R ? R->SmokeColor : FLinearColor(0.8f, 0.8f, 0.82f);

	if (Act != ERYSmokeFx::None)
	{
		ActAge += DeltaTime;
		if (bPackEmpty && ActAge >= PackThrown)
		{
			bPackEmpty = false;
			ThrowPack(bOwnView);
		}
		if (ActAge >= Long[static_cast<int32>(Act)])
		{
			Act = ERYSmokeFx::None;
		}
	}
	const bool bDraws = IsDrawing();
	const bool bLighting = Act == ERYSmokeFx::Light;
	const bool bFlicks = Act == ERYSmokeFx::Flick;
	const bool bStubs = Act == ERYSmokeFx::Stub;
	const bool bAtTray = (bStubs || Act == ERYSmokeFx::Ash) && bTrayKnown;
	const bool bPressed = bStubs && ActAge >= StubDown; // out, and it crumples

	// ---- numbers of the look
	const float Wanted = bPressed ? FMath::Min(ShownLeft, StubShare) : IsOut() ? static_cast<float>(State.Left) / FRYSmokeState::Steps : ShownLeft;
	ShownLeft = IsOut() && !State.bLit ? 1.f : FMath::FInterpTo(ShownLeft, Wanted, DeltaTime, bPressed ? 9.f : 2.5f);
	const float ToMouth = bDraws || (bLighting && ActAge < FlameTo + 0.1f) || (Act == ERYSmokeFx::Cough && ActAge < 0.12f) ? 1.f : 0.f;
	Mouth = FMath::FInterpConstantTo(Mouth, ToMouth, DeltaTime, ToMouth > Mouth ? 4.5f : 3.2f);
	const bool bFlameOn = bLighting && ActAge > FlameFrom && ActAge < FlameTo;
	Glow = FMath::FInterpTo(Glow, bDraws && Mouth > 0.8f ? 1.f : bLighting && ActAge > Caught ? 0.8f : 0.f, DeltaTime, 5.f);

	// ---- in the own view (camera space: x forward, y right, z up)
	const float Time = GetWorld()->GetTimeSeconds();
	const float Up = Ramp(Mouth, 0.f, 1.f);
	FTransform CigaretteInView, LighterInView, PackInView;
	if (bLips)
	{
		FVector Tip = FMath::Lerp(TableTip, TableDrawTip, static_cast<double>(Up)) + FVector(0.0, 0.0, 0.08 * FMath::Sin(Time * 1.5f));
		if (Act == ERYSmokeFx::TakeOut)
		{
			Tip += FVector(0.0, 3.0, -6.0) * (1.f - Ramp(ActAge, OutOfPack, TakeOutSeconds)); // from below, out of the pack
		}
		else if (Act == ERYSmokeFx::Cough)
		{
			Tip.Z -= 0.7 * FMath::Abs(FMath::Sin(ActAge * 7.5f)) * (1.f - ActAge / CoughSeconds);
		}
		else if (bFlicks)
		{
			// Back, and off it goes to the right
			Tip += FVector(-1.0, -1.6, -1.2) * Ramp(ActAge, 0.f, LetsGo * 0.75f) + FVector(1.5, 5.0, 3.5) * Ramp(ActAge, LetsGo * 0.75f, LetsGo);
		}
		// The tip stays in sight while the paper gets shorter
		const FVector Axis = FMath::Lerp(TableAxis, TableDrawAxis, static_cast<double>(Up)).GetSafeNormal();
		CigaretteInView = InView(Tip - Axis * (FilterLength + PaperLength * ShownLeft), Axis, FVector::UpVector);
		PackUp = 0.f;
	}
	else if (bOwnView)
	{
		const float Walks = FMath::Clamp(static_cast<float>(P->GetVelocity().Size2D()) / 300.f, 0.f, 1.f);
		const FVector Sway(0.0, 0.35 * Walks * FMath::Sin(Time * 4.5f), 0.55 * Walks * FMath::Sin(Time * 9.f) + 0.18 * FMath::Sin(Time * 1.5f));
		FVector At = FMath::Lerp(RestAt + Sway, MouthAt + Sway * 0.25, static_cast<double>(Up));
		At += FVector(0.0, 3.0, -2.5) * FMath::Sin(Up * UE_PI); // round the own chin, not through it
		// The palm towards him, the fingers up to the left
		FVector Axis = FMath::Lerp(RestAxis, MouthAxis, static_cast<double>(Up));
		FVector Front = FMath::Lerp(RestFront, MouthFront, static_cast<double>(Up));
		if (Act == ERYSmokeFx::TakeOut)
		{
			const float Out = Ramp(ActAge, OutOfPack - 0.12f, OutOfPack + 0.2f), Home = Ramp(ActAge, OutOfPack + 0.15f, TakeOutSeconds);
			At = FMath::Lerp(FMath::Lerp(PullAt, PullAt + FVector(0.0, 3.5, 6.0), static_cast<double>(Out)), At, static_cast<double>(Home));
			Axis = FMath::Lerp(PullAxis, Axis, static_cast<double>(Home)); // pulled out by the filter
			Front = FMath::Lerp(PullFront, Front, static_cast<double>(Home));
		}
		else if (bFlicks)
		{
			const float Back = Ramp(ActAge, 0.f, LetsGo * 0.7f) * (1.f - Ramp(ActAge, LetsGo * 0.7f, LetsGo));
			const float Out = Ramp(ActAge, LetsGo * 0.7f, LetsGo + 0.05f) * (1.f - Ramp(ActAge, LetsGo + 0.1f, FlickSeconds));
			At += FVector(-5.0, 2.0, 4.0) * Back + FVector(9.0, -4.0, 3.0) * Out;
			Axis = FMath::Lerp(Axis, FVector(0.9, -0.2, 0.4), static_cast<double>(Out));
		}
		else if (Act == ERYSmokeFx::Cough)
		{
			At += FVector(-2.0, 1.0, -3.0) * FMath::Abs(FMath::Sin(ActAge * 7.5f)) * (1.f - ActAge / CoughSeconds);
		}
		CigaretteInView = InView(At, Axis.GetSafeNormal(), Front);
		if (bAtTray)
		{
			CigaretteInView = OverTray(CigaretteInView, false);
		}

		// The lighter comes up from the left to the tip, the pack the same way
		const float LighterUp = bLighting ? Ramp(ActAge, 0.f, 0.35f) * (1.f - Ramp(ActAge, FlameTo, LightSeconds)) : 0.f;
		const FVector Tip = CigaretteInView.TransformPosition(FVector(0.0, 0.0, FilterLength + PaperLength * ShownLeft));
		LighterInView = InView(FMath::Lerp(FVector(27.0, -15.0, -30.0), Tip + FVector(1.2, -0.6, -LighterFlameAt.Z - 1.6), static_cast<double>(LighterUp)), LighterAxis.GetSafeNormal(), LighterFront);
		// G-174: it stays up for a moment, so that he can read how many are left
		PackClock += DeltaTime;
		const bool bStays = IsOut() && !State.bLit && !bLighting && PackClock < PackStays;
		PackUp = FMath::FInterpConstantTo(PackUp, bStays ? 1.f : 0.f, DeltaTime, bLighting ? 7.f : 4.f);
		PackInView = InView(FMath::Lerp(PackAt + FVector(-3.0, -9.0, -16.0), PackAt, static_cast<double>(Ramp(PackUp, 0.f, 1.f))), PackAxis.GetSafeNormal(), PackFront);
	}
	else
	{
		PackUp = 0.f;
	}
	if (bLips && bAtTray)
	{
		CigaretteInView = OverTray(CigaretteInView, true);
	}

	// ---- the things themselves
	const bool bGone = Now() - LetGoAt < AnswerSeconds; // on his own screen: the server's answer is under way
	const bool bInFingers = bFlicks ? ActAge < LetsGo : bStubs ? ActAge < StubLetsGo : IsOut() && !bGone && !(Act == ERYSmokeFx::TakeOut && ActAge < OutOfPack - 0.12f);
	const bool bPackOut = bOwnView ? PackUp > 0.02f : Act == ERYSmokeFx::TakeOut && ActAge < TakeOutSeconds - 0.05f;
	const bool bLighterOut = bLighting && ActAge < LightSeconds - 0.05f && !(bOwnView && bPackOut); // one thing at a time in the left hand
	const USkeletalMesh* Body = P->GetMesh() ? P->GetMesh()->GetSkeletalMeshAsset() : nullptr;
	FTransform InRight, InLeft;
	FVector FlameInLeft = FVector::ZeroVector;
	if (!bOwnView && Body)
	{
		if (HoldsOf.Get() != Body)
		{
			// Looks up the whole hand by name: once for every body
			HoldsOf = Body;
			FRYHandRig::BodyHold(Body, FRYHandRig::Right, ERYHandPose::Smoke, Holds[0]);
			FRYHandRig::BodyHold(Body, FRYHandRig::Left, ERYHandPose::Lighter, Holds[1]);
			FRYHandRig::BodyHold(Body, FRYHandRig::Left, ERYHandPose::PackHold, Holds[2]);
		}
		// The bone's scale is in them
		InRight = FTransform(Holds[0].GetRotation(), Holds[0].TransformPosition(FVector(0.0, 0.0, -GripAt)));
		const FTransform& Grip = Holds[bPackOut ? 2 : 1];
		InLeft = FTransform(Grip.GetRotation(), Grip.GetLocation());
		FlameInLeft = Grip.TransformPosition(LighterFlameAt);
	}
	Hang(Cigarette, CigaretteMesh, bInFingers, bOwnView, RightHand, CigaretteInView, InRight);
	Hang(Lighter, LighterMesh, bLighterOut && !bLips, bOwnView, LeftHand, LighterInView, InLeft);
	Hang(Pack, R ? R->HandMesh.Get() : nullptr, bPackOut && !bLips, bOwnView, LeftHand, PackInView, InLeft);
	ShowPackNumber(bOwnView && bPackOut);
	Hang(Flame, FlameMesh, bFlameOn && !bLips, bOwnView, LeftHand, FTransform(LighterInView.GetRotation(), LighterInView.TransformPosition(LighterFlameAt)),
		FTransform(InLeft.GetRotation(), FlameInLeft));
	if (Cigarette)
	{
		Cigarette->SetCustomPrimitiveDataFloat(0, ShownLeft);
		Cigarette->SetCustomPrimitiveDataFloat(1, !bPressed && (State.bLit || bFlicks || bStubs || (bLighting && ActAge > Caught)) ? 1.f : 0.f);
		Cigarette->SetCustomPrimitiveDataFloat(2, Glow);
		Cigarette->SetCustomPrimitiveDataFloat(3, bPressed ? 1.f : 0.f); // cold, but burnt
	}
	if (Flame && bFlameOn)
	{
		Flame->SetCustomPrimitiveDataFloat(0, Ramp(ActAge, FlameFrom, FlameFrom + 0.12f) * (1.f - Ramp(ActAge, FlameTo - 0.08f, FlameTo)));
	}

	// ---- the own hands
	if (URYFirstPersonHands* Hands = bOwnView && !bLips ? P->GetFirstPersonHands() : nullptr)
	{
		if ((IsOut() && !bGone) || bFlicks || bStubs)
		{
			Hands->HoldSmall(FRYHandRig::Right, ERYHandPose::Smoke, FTransform(CigaretteInView.GetRotation(), CigaretteInView.TransformPosition(FVector(0.0, 0.0, GripAt))));
		}
		if (bLighterOut)
		{
			Hands->HoldSmall(FRYHandRig::Left, ERYHandPose::Lighter, LighterInView);
		}
		else if (bPackOut)
		{
			Hands->HoldSmall(FRYHandRig::Left, ERYHandPose::PackHold, PackInView);
		}
	}

	// ---- sounds and jolts at their moment
	auto Moment = [this](int32 Step, float At)
	{
		if (ActStep == Step && ActAge >= At)
		{
			++ActStep;
			return true;
		}
		return false;
	};
	if (bLighting)
	{
		if (Moment(0, FlameFrom - 0.12f))
		{
			PlayAtMouth(AnyOf(LighterStrikeSounds), 0.9f);
		}
		else if (Moment(1, FlameTo))
		{
			PlayAtMouth(LighterCloseSound, 0.8f);
		}
	}
	else if (Act == ERYSmokeFx::Cough)
	{
		for (int32 i = 0; i < CoughBursts; ++i)
		{
			if (Moment(i, 0.03f + 0.26f * i))
			{
				if (!bAtTable) // there the view stands still
				{
					URYTactileFX::CameraKick(P, FVector(-1.5, 0.0, -2.5), FRotator(-2.6f, FMath::FRandRange(-0.8f, 0.8f), 0.f)); // only his own camera
				}
				PuffDebt += 7.f;
			}
		}
	}
	else if (bFlicks && Moment(0, LetsGo))
	{
		PlayAtMouth(FlickSound, 0.8f);
		ThrowCigarette(bOwnView);
	}
	else if (Act == ERYSmokeFx::Ash)
	{
		for (int32 i = 0; i < UE_ARRAY_COUNT(AshTaps); ++i)
		{
			if (Moment(i, AshTaps[i]))
			{
				AshFalls();
			}
		}
	}
	else if (bStubs)
	{
		if (Moment(0, StubDown))
		{
			PlayAtTray(OutSound, 0.9f);
			StubSmokes();
		}
		else if (Moment(1, StubLetsGo))
		{
			LetGoAt = IsOut() ? Now() : -100.0;
			if (ARYSmokeField* Field = bTrayKnown ? ARYSmokeField::Get(this) : nullptr)
			{
				// Its burnt end in the ash, the filter against the rim
				const FVector Out = FRotator(0.0, FMath::FRandRange(0.f, 360.f), 0.0).Vector();
				const FVector Down = -(Out * 0.82 + FVector(0.0, 0.0, 0.57));
				const FVector End = FVector(0.0, 0.0, 1.0) - Out * 0.9 - Down * ((FilterLength + PaperLength * StubShare) * StubScale);
				Field->LayStub(CigaretteMesh, FTransform(FRotationMatrix::MakeFromZ(Down).ToQuat(), End, FVector(StubScale)) * Tray, FMath::Min(ShownLeft, StubShare));
				StubSmokes();
			}
		}
	}
	if (bDraws && Mouth > 0.7f && DrawLoop)
	{
		if (!DrawSound)
		{
			DrawSound = UGameplayStatics::SpawnSoundAttached(DrawLoop, P->GetRootComponent(), NAME_None, FVector(0.0, 0.0, 60.0), EAttachLocation::KeepRelativeOffset, true, 0.6f, 1.f, 0.f, CloseSounds, nullptr, false);
		}
		if (DrawSound)
		{
			// It gets sharper towards the cough
			DrawSound->SetPitchMultiplier(1.f + 0.25f * Glow);
			if (!bDrawSounds)
			{
				DrawSound->FadeIn(0.05f);
				bDrawSounds = true;
			}
		}
	}
	else if (DrawSound && bDrawSounds)
	{
		DrawSound->FadeOut(0.12f, 0.f);
		bDrawSounds = false;
	}

	SmokeTick(DeltaTime, bOwnView, Tint);
}

// ---------------------------------------------------------------------------------------------------------------------
// G-174: thrown away, the ashtray, the number on the pack

void UCOMP_Smoking::ThrowCigarette(bool bOwnView)
{
	using namespace SmokingLocal;
	const ACH_Prisoner* P = Prisoner();
	LetGoAt = IsOut() ? Now() : -100.0; // the server's answer hides it for good
	ARYSmokeField* Field = ARYSmokeField::Get(this);
	if (!Field || !Cigarette)
	{
		return;
	}
	const bool bButt = ShownLeft < ButtShare;
	FRYThrown It;
	It.Mesh = bButt ? ButtMesh : CigaretteMesh;
	It.Left = ShownLeft;
	It.TipAt = bButt ? 0.f : static_cast<float>(FilterLength + PaperLength * ShownLeft);
	It.OnItsBack = bButt ? -1.f : CigaretteRadius;
	It.Lands = OutSound;
	It.Close = CloseSounds;
	It.From = Cigarette->GetComponentLocation();
	It.Speed = FRotator(0.0, P->GetBaseAimRotation().Yaw, 0.0).Vector() * 260.0 + FVector(0.0, 0.0, 130.0) + P->GetVelocity();
	if (AtTable())
	{
		// Beside his stool, not among the cards
		const FTransform Seat = P->GetSeat()->GetComponentTransform();
		It.From = bOwnView ? Cigarette->GetComponentTransform().TransformPosition(FVector(0.0, 0.0, FilterLength)) : Seat.TransformPosition(FVector(0.0, 38.0, 75.0));
		It.Speed = Seat.TransformVectorNoScale(bOwnView ? FVector(-10.0, 190.0, 110.0) : FVector(-5.0, 150.0, 120.0));
	}
	Field->Throw(It);
}

void UCOMP_Smoking::ThrowPack(bool bOwnView)
{
	const ACH_Prisoner* P = Prisoner();
	const FRYCanteenRow* R = Row();
	ARYSmokeField* Field = ARYSmokeField::Get(this);
	if (!Field || !R || !R->HandMesh)
	{
		return;
	}
	// Crushed in the left hand
	FRYThrown It;
	It.Mesh = R->HandMesh;
	It.bGlows = false;
	It.Scale = FVector(0.62, 1.06, 0.7);
	It.OnItsBack = 0.7f;
	It.Lands = FlickSound;
	It.Close = CloseSounds;
	const FRotator Ahead(0.0, P->GetBaseAimRotation().Yaw, 0.0);
	It.Speed = Ahead.RotateVector(FVector(70.0, -130.0, 90.0)) + P->GetVelocity();
	if (AtTable())
	{
		const FTransform Seat = P->GetSeat()->GetComponentTransform();
		It.From = Seat.TransformPosition(FVector(0.0, -40.0, 72.0));
		It.Speed = Seat.TransformVectorNoScale(FVector(-10.0, -110.0, 60.0));
	}
	else if (bOwnView)
	{
		FTransform Eye;
		const USceneComponent* Parent = EyeParent(Eye);
		It.From = (Eye * Parent->GetComponentTransform()).TransformPositionNoScale(FVector(28.0, -13.0, -17.0));
	}
	else
	{
		It.From = P->GetMesh() ? P->GetMesh()->GetSocketLocation(SmokingLocal::LeftHand) : P->GetActorLocation();
	}
	PlayAtMouth(PackSound, 0.6f);
	Field->Throw(It);
}

FTransform UCOMP_Smoking::OverTray(const FTransform& Held, bool bLips) const
{
	using namespace SmokingLocal;
	const bool bStubs = Act == ERYSmokeFx::Stub;
	const float There = Ramp(ActAge, 0.f, TrayThere) * (1.f - (bStubs ? Ramp(ActAge, StubLetsGo + 0.04f, StubSeconds) : Ramp(ActAge, AshBack, AshSeconds)));
	FTransform Eye;
	const USceneComponent* Parent = EyeParent(Eye);
	Eye = Eye * Parent->GetComponentTransform();
	const FVector Ahead = (Tray.GetLocation() - Eye.GetLocation()).GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
	FVector Tip(0.0, 0.0, 3.6); // over the rim
	if (bStubs)
	{
		const float Down = Ramp(ActAge, TrayThere - 0.08f, StubDown);
		Tip.Z = FMath::Lerp(3.6, 1.2, static_cast<double>(Down));
		Tip.X = 0.35 * Down * FMath::Sin(ActAge * 26.f); // ground out
	}
	else
	{
		for (const float Tap : AshTaps)
		{
			Tip.Z -= 1.0 * FMath::Max(0.f, 1.f - FMath::Abs(ActAge - Tap) / 0.075f);
		}
	}
	Tip = Eye.InverseTransformPositionNoScale(Tray.TransformPositionNoScale(Tip));
	if (!bLips)
	{
		Tip = Tip.GetClampedToMaxSize(62.0); // no farther than his arm
	}
	const FVector Axis = Eye.InverseTransformVectorNoScale((Ahead * 0.55 - FVector::UpVector * 0.83).GetSafeNormal());
	FTransform Way;
	Way.Blend(Held, InView(Tip - Axis * (FilterLength + PaperLength * ShownLeft), Axis, FVector(0.35, -0.75, 0.55)), There);
	return Way;
}

void UCOMP_Smoking::PlayAtTray(USoundBase* Sound, float Volume) const
{
	if (Sound && bTrayKnown)
	{
		UGameplayStatics::PlaySoundAtLocation(this, Sound, Tray.GetLocation(), FRotator::ZeroRotator, Volume, FMath::FRandRange(0.95f, 1.05f), 0.f, CloseSounds);
	}
}

void UCOMP_Smoking::AshFalls() const
{
	if (!bTrayKnown || !WasOnScreen())
	{
		return;
	}
	PlayAtTray(FlickSound, 0.35f);
	FRYBurstParams Flakes = FRYBurstParams::Chips(FLinearColor(0.34f, 0.33f, 0.32f), 5);
	Flakes.Speed = 16.f;
	Flakes.ConeDegrees = 40.f;
	Flakes.Gravity = 380.f;
	Flakes.Life = 0.28f;
	Flakes.SizeCm = 0.4f;
	Flakes.EndSizeScale = 0.5f;
	const FVector At = Tray.TransformPosition(FVector(0.0, 0.0, 3.0));
	URYTactileFX::Burst(this, At, -FVector::UpVector, Flakes);
	if (ARYSmokeField* Field = ARYSmokeField::Get(this))
	{
		FRYSmokePuff Puff;
		Puff.At = At;
		Puff.Speed = FVector(0.0, 0.0, 9.0);
		Puff.Size = 1.5f;
		Puff.EndSize = 7.f;
		Puff.Life = 0.7f;
		Puff.Opacity = 0.22f;
		Field->Add(Puff);
	}
}

void UCOMP_Smoking::StubSmokes() const
{
	ARYSmokeField* Field = bTrayKnown && WasOnScreen() ? ARYSmokeField::Get(this) : nullptr;
	for (int32 i = 0; Field && i < 5; ++i)
	{
		FRYSmokePuff Puff;
		Puff.LookFrom = i < 3 ? 12 : 0;
		Puff.LookTo = i < 3 ? 15 : 7;
		Puff.At = Tray.TransformPosition(FVector(FMath::FRandRange(-0.8f, 0.8f), FMath::FRandRange(-0.8f, 0.8f), 1.8f + 1.2f * i));
		Puff.Speed = FVector(FMath::FRandRange(-3.f, 3.f), FMath::FRandRange(-3.f, 3.f), FMath::FRandRange(10.f, 20.f));
		Puff.Drag = 0.6f;
		Puff.Waver = 2.f;
		Puff.Size = 1.6f;
		Puff.EndSize = i < 3 ? 6.f : 10.f;
		Puff.Stretch = i < 3 ? 2.f : 1.f;
		Puff.Life = FMath::FRandRange(1.1f, 1.9f);
		Puff.Opacity = 0.4f;
		Field->Add(Puff);
	}
}

void UCOMP_Smoking::ShowPackNumber(bool bShown)
{
	const UStaticMesh* Mesh = Pack ? Pack->GetStaticMesh() : nullptr;
	if (!bShown || !Mesh)
	{
		if (PackLabel)
		{
			PackLabel->SetVisibility(false);
			PackNumber->SetVisibility(false);
		}
		return;
	}
	if (!PackLabel)
	{
		ACH_Prisoner* P = Prisoner();
		PackLabel = NewObject<UStaticMeshComponent>(P);
		PackLabel->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane")));
		if (UMaterialInterface* Plain = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial")))
		{
			UMaterialInstanceDynamic* Paper = UMaterialInstanceDynamic::Create(Plain, PackLabel);
			Paper->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.80f, 0.72f, 0.55f));
			PackLabel->SetMaterial(0, Paper);
		}
		PackLabel->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		PackLabel->SetCastShadow(false);
		PackLabel->SetupAttachment(Pack);
		PackLabel->RegisterComponent();
		PackNumber = NewObject<UTextRenderComponent>(P);
		PackNumber->SetHorizontalAlignment(EHTA_Center);
		PackNumber->SetVerticalAlignment(EVRTA_TextCenter);
		PackNumber->SetTextRenderColor(FColor(28, 18, 12));
		PackNumber->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		PackNumber->SetCastShadow(false);
		PackNumber->SetupAttachment(Pack);
		PackNumber->RegisterComponent();
	}
	// A strip of tape across the lower part of its front (+X), whatever pack it is
	const FBox Box = Mesh->GetBoundingBox();
	const FVector Size = Box.GetSize();
	const double High = Size.Z * 0.24;
	const FVector At(Box.Max.X + 0.05, Box.GetCenter().Y, Box.Min.Z + Size.Z * 0.2);
	PackLabel->SetRelativeLocationAndRotation(At, FRotator(-90.f, 0.f, 0.f));
	PackLabel->SetRelativeScale3D(FVector(High, Size.Y * 0.86, 1.0) / 100.0);
	PackLabel->SetVisibility(true);
	const FString Words = GetPackText();
	if (PackNumber->Text.ToString() != Words)
	{
		PackNumber->SetText(FText::FromString(Words));
	}
	PackNumber->SetWorldSize(static_cast<float>(High * 0.95));
	PackNumber->SetRelativeLocation(At + FVector(0.04, 0.0, 0.0));
	PackNumber->SetVisibility(true);
}

void UCOMP_Smoking::SmokeTick(float DeltaTime, bool bOwnView, const FLinearColor& Tint)
{
	using namespace SmokingLocal;
	const bool bBlows = (Act == ERYSmokeFx::Blow || Act == ERYSmokeFx::Ring) && ActAge >= BlowFrom;
	const bool bThread = IsLit() && !IsDrawing() && Cigarette && Cigarette->IsVisible();
	if ((!bBlows && !bThread && PuffDebt < 1.f && !(IsDrawing() && !bOwnView)) || !WasOnScreen())
	{
		return;
	}
	ARYSmokeField* Field = ARYSmokeField::Get(this);
	if (!Field)
	{
		return;
	}
	const ACH_Prisoner* P = Prisoner();
	const FVector Carried = P->GetVelocity() * 0.75;
	const float Cloud = AtTable() ? TableCloud : 1.f;

	// The filter lies between the lips now: remembered for the smoke that comes out of there
	if (IsDrawing() && !bOwnView && Mouth >= 1.f && Act == ERYSmokeFx::None && Cigarette && P->GetMesh())
	{
		LipsInHead = P->GetMesh()->GetSocketTransform(Head).InverseTransformPosition(Cigarette->GetComponentLocation());
		bLipsKnown = true;
	}

	auto Between = [](float WeakLo, float WeakHi, float FullLo, float FullHi, float Share)
	{
		return FMath::FRandRange(FMath::Lerp(WeakLo, FullLo, Share), FMath::Lerp(WeakHi, FullHi, Share));
	};
	FVector At, Way;
	MouthNow(bOwnView, At, Way);
	if (Act == ERYSmokeFx::Ring)
	{
		if (bBlows && ActStep == 0)
		{
			ActStep = 1;
			constexpr int32 Num = 18;
			const FVector Side = FVector::CrossProduct(FVector::UpVector, Way).GetSafeNormal(UE_SMALL_NUMBER, FVector::RightVector), Over = FVector::CrossProduct(Way, Side);
			for (int32 i = 0; i < Num; ++i)
			{
				const double Angle = UE_TWO_PI * i / Num;
				FRYSmokePuff Puff;
				Puff.LookFrom = 10;
				Puff.LookTo = 11;
				Puff.Out = Side * FMath::Cos(Angle) + Over * FMath::Sin(Angle);
				Puff.Along = Over * FMath::Cos(Angle) - Side * FMath::Sin(Angle);
				Puff.Way = Way;
				Puff.RollStart = (i % 2) * UE_PI + FMath::FRandRange(-0.4f, 0.4f);
				Puff.At = At + Way * 4.0 + Puff.Out * 2.6;
				Puff.Speed = Way * 92.0 + Puff.Out * 9.5 + Carried;
				Puff.Drag = 0.55f;
				Puff.Rise = 1.2f;
				Puff.Size = 3.8f;
				Puff.EndSize = 12.5f;
				Puff.Stretch = 1.45f;
				Puff.Life = FMath::FRandRange(2.5f, 2.9f);
				Puff.Opacity = 0.8f;
				Puff.Tint = Tint;
				Field->Add(Puff);
			}
		}
	}
	else if (bBlows && ActAge <= BlowFrom + FMath::Lerp(0.36f, 0.7f, ActAmount))
	{
		PuffDebt += DeltaTime * FMath::Lerp(20.f, 46.f, ActAmount);
		for (; PuffDebt >= 1.f; PuffDebt -= 1.f)
		{
			// Every fourth is a thick one in the middle
			const bool bCore = ++PuffsBlown % 4 == 0;
			FRYSmokePuff Puff;
			Puff.LookFrom = bCore ? 8 : 0;
			Puff.LookTo = bCore ? 9 : 7;
			Puff.At = At + Way * FMath::FRandRange(0.f, 5.f);
			Puff.Speed = FMath::VRandCone(Way, FMath::DegreesToRadians(FMath::Lerp(7.f, 12.f, ActAmount) * (bCore ? 0.5f : 1.f))) * Between(75.f, 135.f, 130.f, 270.f, ActAmount) * (bCore ? 1.1 : 1.0) * Cloud + Carried;
			Puff.Drag = 2.1f;
			Puff.Rise = 6.f;
			Puff.Waver = 4.f;
			Puff.Size = FMath::Lerp(4.f, 6.f, ActAmount);
			Puff.EndSize = Between(28.f, 42.f, 62.f, 100.f, ActAmount) * (bCore ? 0.6f : 1.f) * Cloud;
			Puff.Life = Between(1.5f, 2.3f, 2.6f, 4.f, ActAmount) * (bCore ? 0.55f : 1.f) * Cloud;
			Puff.Opacity = FMath::Lerp(0.34f, 0.46f, ActAmount) * (bCore ? 1.3f : 1.f);
			Puff.Tint = Tint;
			Field->Add(Puff);
		}
	}
	else if (Act == ERYSmokeFx::Cough)
	{
		for (; PuffDebt >= 1.f; PuffDebt -= 1.f)
		{
			const bool bThick = ++PuffsBlown % 3 == 0;
			FRYSmokePuff Puff;
			Puff.LookFrom = bThick ? 8 : 0;
			Puff.LookTo = bThick ? 9 : 7;
			Puff.At = At;
			Puff.Speed = FMath::VRandCone(Way - FVector(0.0, 0.0, 0.22), FMath::DegreesToRadians(22.f)) * FMath::FRandRange(70.f, 180.f) + Carried;
			Puff.Drag = 3.f;
			Puff.Rise = 8.f;
			Puff.Waver = 3.f;
			Puff.Size = 4.f;
			Puff.EndSize = FMath::FRandRange(18.f, 34.f);
			Puff.Life = FMath::FRandRange(0.9f, 1.6f);
			Puff.Opacity = 0.5f;
			Puff.Tint = Tint;
			Field->Add(Puff);
		}
	}

	if (bThread)
	{
		ThreadClock += DeltaTime;
		const float Every = bOwnView ? 0.15f : 0.22f;
		if (ThreadClock >= Every)
		{
			ThreadClock = FMath::Fmod(ThreadClock, Every);
			FRYSmokePuff Puff;
			const bool bCalm = ++PuffsBlown % 3 != 0;
			Puff.LookFrom = 12;
			Puff.LookTo = bCalm ? 12 : 15;
			Puff.At = Cigarette->GetComponentTransform().TransformPosition(FVector(0.0, 0.0, FilterLength + PaperLength * ShownLeft + 0.6));
			Puff.Speed = FVector(0.0, 0.0, 15.0) + Carried * 0.5;
			Puff.Phase = FMath::Fmod(GetWorld()->GetTimeSeconds(), 1000.0) * ARYSmokeField::ThreadWave;
			Puff.Drag = 0.35f;
			Puff.Rise = 4.f;
			Puff.Waver = 2.4f;
			Puff.Size = bOwnView ? 1.7f : 2.6f;
			Puff.EndSize = bOwnView ? 5.2f : 9.f;
			Puff.Stretch = 2.1f;
			Puff.Life = FMath::FRandRange(2.1f, 2.3f);
			Puff.Opacity = bOwnView ? 0.55f : 0.75f;
			Puff.Tint = Tint;
			if (bOwnView && Cloud < 1.f)
			{
				// It would rise right before his eyes: a breath of air takes it away along the right edge
				Puff.Speed = P->GetSeat()->GetComponentTransform().TransformVectorNoScale(FVector(9.0, 3.0, 11.0));
				Puff.Life *= 0.7f;
				Puff.Size = 1.2f;
				Puff.EndSize = 3.6f;
			}
			Field->Add(Puff);
		}
	}
}
